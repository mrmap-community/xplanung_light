from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
import requests
from django.shortcuts import render
from xplanung_light.forms import RegistrationForm
from xplanung_light.helper.aktivierung import sende_aktivierungsmail
from django.contrib.gis.gdal import OGRGeometry
from django.shortcuts import redirect
from django.contrib.auth import login
from xplanung_light.models import AdministrativeOrganization, BPlanSpezExterneReferenz, BPlan, FPlan, FPlanSpezExterneReferenz
from xplanung_light.models import BPlanBeteiligung, BPlanBeteiligungBeitragAnhang, BPlanBeteiligungBeitrag
from xplanung_light.models import FPlanBeteiligung, FPlanBeteiligungBeitragAnhang, FPlanBeteiligungBeitrag
from xplanung_light.models import AdminOrgaUser, ConsentOption
from xplanung_light.models import RequestForRole
import uuid
from django.db import transaction
import xml.etree.ElementTree as ET
import defusedxml.ElementTree as defused_ET
from django.urls import reverse
from xplanung_light.helper.xplanung import XPlanung
from django.contrib import messages
from xplanung_light.forms import RegistrationForm, BPlanImportForm, BPlanImportArchivForm, FPlanImportForm, FPlanImportArchivForm
from xplanung_light.forms import RequestForRoleRefuseForm, RequestForRoleConfirmForm
from xplanung_light.filter import BPlanIdFilter, FPlanIdFilter
from xplanung_light.views.obergrenzen import (max_plaene_getfeatureinfo,
                                              kuerze_feature_count,
                                              kuerze_id_parameter,
                                              verwerfe_ows_schreibparameter,
                                              cors_erlaubnis)
from django.http import HttpResponse
import mapscript
from django.shortcuts import get_object_or_404
from urllib.parse import parse_qs
from xplanung_light.helper.mapfile import (MapfileGenerator, postgis_data_klausel,
                                           verbindung_fuer_mapserver)
# for caching mapfiles ;-)
from django.core.cache import cache
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponseBadRequest, HttpResponse, JsonResponse
import os
from xplanung_light.views.bplan import BPlanDetailView, BPlanListViewHtml
from xplanung_light.views import views
from django.utils import timezone
import datetime
from django.db.models import Count, F, Value, Q
from django.core.serializers import serialize
import json
from django.contrib.gis.db.models.functions import AsGeoJSON
from django.contrib.gis.geos import GEOSGeometry
from xplanung_light.forms import GastBeitragAuthenticateForm
from django.db.models import Subquery, OuterRef, Q
from django.db import connection
from formset.views import FormView
from django.urls import reverse_lazy
from django.contrib import messages
from django.template.loader import render_to_string
from django.core.mail import EmailMultiAlternatives
from django.core.exceptions import ValidationError
import tempfile
from urllib.parse import urlsplit
from django.contrib.auth.mixins import LoginRequiredMixin
from django.apps import apps

# from django.utils.timezone import datetime


def _is_plan_admin(request, plan):
    """Return whether the current user may access a private plan resource."""
    if request.user.is_superuser:
        return True
    if not request.user.is_authenticated:
        return False
    return plan.gemeinde.filter(
        admin_orga_users__user=request.user,
        admin_orga_users__is_admin=True,
    ).exists()


def get_bplan_attachment(request, pk):
    try:
        attachment = BPlanSpezExterneReferenz.objects.select_related().get(pk=pk)
    except BPlanSpezExterneReferenz.DoesNotExist:
        return HttpResponse("Object not found", status=404)

    plan = attachment.bplan
    # Public access requires BOTH a public plan and a public attachment.
    # Private attachments are available only to plan administrators.
    if not (plan.public and attachment.public) and not _is_plan_admin(request, plan):
        if not request.user.is_authenticated:
            return HttpResponse("Unauthorized", status=401)
        return HttpResponse("Forbidden", status=403)

    if not attachment.attachment:
        return HttpResponse("File not found", status=404)
    try:
        if not os.path.exists(attachment.attachment.path):
            return HttpResponse("File not found", status=404)
        return FileResponse(attachment.attachment.open("rb"), as_attachment=True, content_type="application/octet-stream")
    except (FileNotFoundError, ValueError):
        return HttpResponse("File not found", status=404)


def get_fplan_attachment(request, pk):
    try:
        attachment = FPlanSpezExterneReferenz.objects.select_related().get(pk=pk)
    except FPlanSpezExterneReferenz.DoesNotExist:
        return HttpResponse("Object not found", status=404)

    plan = attachment.fplan
    # Public access requires BOTH a public plan and a public attachment.
    # Private attachments are available only to plan administrators.
    if not (plan.public and attachment.public) and not _is_plan_admin(request, plan):
        if not request.user.is_authenticated:
            return HttpResponse("Unauthorized", status=401)
        return HttpResponse("Forbidden", status=403)

    if not attachment.attachment:
        return HttpResponse("File not found", status=404)
    try:
        if not os.path.exists(attachment.attachment.path):
            return HttpResponse("File not found", status=404)
        return FileResponse(attachment.attachment.open("rb"), as_attachment=True, content_type="application/octet-stream")
    except (FileNotFoundError, ValueError):
        return HttpResponse("File not found", status=404)


def get_beteiligung_beitrag_attachment(request, priorize_redacted=True, **kwargs):
    """
    Auslieferung der Anlagen aus den Stellungnahmen

    :param request: Description
    :param pk: Description
    """
    gemeinden = None
    if kwargs['plantyp'] == 'bplan':
        # beitrag = BPlanBeteiligungBeitrag.objects.get(attachments__in=[kwargs['pk']])
        beitrag = get_object_or_404(
            BPlanBeteiligungBeitrag, attachments__in=[kwargs['pk']])
        gemeinden = AdministrativeOrganization.objects.filter(
            bplan__beteiligungen__comments__attachments__in=[kwargs['pk']])
        attachment_model = BPlanBeteiligungBeitragAnhang
    if kwargs['plantyp'] == 'fplan':
        beitrag = get_object_or_404(
            FPlanBeteiligungBeitrag, attachments__in=[kwargs['pk']])
        # beitrag = FPlanBeteiligungBeitrag.objects.get(attachments__in=[kwargs['pk']])
        gemeinden = AdministrativeOrganization.objects.filter(
            fplan__beteiligungen__comments__attachments__in=[kwargs['pk']])
        attachment_model = FPlanBeteiligungBeitragAnhang
    # Nur admins der Gebietskörperschaften oder superuser
    access_allowed = False
    if request.user.is_superuser == False:
        for gemeinde in gemeinden:
            for user in gemeinde.admin_orga_users.all():
                if user.user == request.user and user.is_admin:
                    # Zugriff wird erteilt
                    access_allowed = True
    else:
        access_allowed = True
    # Auch authentifizierten Gast-Nutzern ermöglichen ihre Uploads einzusehen
    if request.user.is_anonymous:
        if 'beitrag_generic_id' in request.session.keys():
            if request.session['beitrag_generic_id'] == str(beitrag.generic_id):
                # print('beitrag id steht in session - activate ...!')
                access_allowed = True
            else:
                return HttpResponse("401 Unauthorized", status=401)
    attachment = get_object_or_404(attachment_model, pk=kwargs['pk'])
    if not access_allowed:
        return HttpResponse("Forbidden", status=403)
    if not os.path.exists(attachment.attachment.path):
        return HttpResponse("File not found", status=404)
    if priorize_redacted == True:
        if hasattr(attachment, 'redacted_version'):
            return FileResponse(attachment.redacted_version.attachment, as_attachment=True, content_type="application/octet-stream")
        else:
            return FileResponse(attachment.attachment, as_attachment=True, content_type="application/octet-stream")
    else:
        return FileResponse(attachment.attachment, as_attachment=True, content_type="application/octet-stream")


def get_beteiligung_beitrag_attachment_orig(request, **kwargs):
    return get_beteiligung_beitrag_attachment(request, priorize_redacted=False, **kwargs)


def xplan_html(request, pk: int):
    if pk:
        orga = get_object_or_404(AdministrativeOrganization, pk=pk)
    else:
        orga = None
    # bplan_list = BPlan.objects.filter(gemeinde=orga)
    # print(bplaene)
    # print(request.GET)
    # Obergrenze: ein Klick in eine Übersichtskarte (und ein direkter Aufruf
    # dieser Seite mit übergroßer ID-Liste) darf höchstens die in den Settings
    # definierte Zahl von Plänen liefern - sonst hängt die anonyme Seite bei
    # großen Beständen fest (XPLANUNG_LIGHT_CONFIG['getfeatureinfo_max_plaene']).
    max_plaene = max_plaene_getfeatureinfo()
    kuerze_id_parameter(request, 'bplan_id__in', max_plaene)
    kuerze_id_parameter(request, 'fplan_id__in', max_plaene)
    if 'bplan_id__in' in request.GET.keys():
        if len(request.GET['bplan_id__in']) == 0:
            bplan_filter = []
        else:
            if orga:
                bplan_filter = BPlanIdFilter(
                    request.GET, queryset=BPlan.objects.filter(gemeinde=orga, public=True))
            else:
                bplan_filter = BPlanIdFilter(
                    request.GET, queryset=BPlan.objects.filter(public=True))
    else:
        bplan_filter = []
    if 'fplan_id__in' in request.GET.keys():
        if len(request.GET['fplan_id__in']) == 0:
            fplan_filter = []
        else:
            if orga:
                fplan_filter = FPlanIdFilter(
                    request.GET, queryset=FPlan.objects.filter(gemeinde=orga, public=True))
            else:
                fplan_filter = FPlanIdFilter(
                    request.GET, queryset=FPlan.objects.filter(public=True))
    else:
        fplan_filter = []
    if bplan_filter == [] and fplan_filter == []:
        response = render(request, 'xplanung_light/empty_feature_info.html')
        # CORS-Wert: '*' ohne Konfiguration, sonst der erlaubte Origin
        # (obergrenzen.cors_erlaubnis, XPLANUNG_LIGHT_CORS_ERLAUBTE_HOSTS)
        response['Access-Control-Allow-Origin'] = cors_erlaubnis(request)
        response['Content-Security-Policy'] = "frame-ancestors 'self' https://www.geoportal.rlp.de"
        # TODO: Allow integration in website of contact for administrative unit
        return response
    else:
        response = render(request, 'xplanung_light/xplan_list_html.html',
                          {'bplan_list': bplan_filter, 'fplan_list': fplan_filter})
        # CORS-Wert: '*' ohne Konfiguration, sonst der erlaubte Origin
        # (obergrenzen.cors_erlaubnis, XPLANUNG_LIGHT_CORS_ERLAUBTE_HOSTS)
        response['Access-Control-Allow-Origin'] = cors_erlaubnis(request)
        response['Content-Security-Policy'] = "frame-ancestors 'self' https://www.geoportal.rlp.de"
        # TODO: Allow integration in website of contact for administrative unit
        return response


def ows_beteiligungen(request):
    from django.contrib.sites.shortcuts import get_current_site
    """
    OWS für die laufenden Beteiligungsverfahren, hier müssen wir zwischen Spatialite und PostGIS unterscheiden!
    """
    # Verbindung für die Ebenen: bei angegebenem libpq-Dienst nur "service=…",
    # sonst die Einzelangaben ohne leere Felder. Früher stand hier das
    # Bank-Passwort im Klartext, und derselbe Text ging in den Mapfile-Cache.
    # Die eigene connection wird weitergegeben: der Helper kommt aus
    # helper/mapfile.py und würde sonst dessen Verbindung ansehen, nicht die des
    # Views.
    connection_string = verbindung_fuer_mapserver(connection)
    qs = parse_qs(request.META['QUERY_STRING'])
    req = mapscript.OWSRequest()
    # TODO - auch POST unterstützen!
    # FEATURE_COUNT auf die Obergrenze begrenzen: diese View liefert die
    # HTML-Trefferliste (Template offenlagen.html) ohne weitere Bearbeitung an
    # den Client und ein klassisches MapServer-Template kann die Zahl der
    # Features nicht selbst begrenzen
    # (XPLANUNG_LIGHT_CONFIG['getfeatureinfo_max_plaene']).
    kuerze_feature_count(qs, max_plaene_getfeatureinfo())
    # SLD/SLD_BODY bleiben draußen: MapServer würde die URL selbst abrufen
    verwerfe_ows_schreibparameter(qs)
    for k, v in qs.items():
        req.setParameter(k, ','.join(v))
        # print(str(k) + "-" + str(v))
    map_file_string = ''
    # TODO Cache einführen - wie bei ows
    with open(os.path.join(str(settings.BASE_DIR), "xplanung_light/mapserver/mapfiles/beteiligungen.map")) as file:
        map_file_string = file.read()
        # Überschreiben der Online Resource
        # TODO http/https zentral konfigurieren
        if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
            map_file_string = map_file_string.replace('<wms_onlineresource>', request.build_absolute_uri(
                reverse('beteiligungen-map')).replace('http://', 'https://'))
            base_uri = 'https://' + str(get_current_site(request).domain)
        else:
            map_file_string = map_file_string.replace(
                '<wms_onlineresource>', request.build_absolute_uri(reverse('beteiligungen-map')))
            base_uri = 'http://' + str(get_current_site(request).domain)
        # Überschreiben der Metadaten  - kommen aus den settings
        mapping = {
            'organization_name': '<ows_contactorganization>',
            'person_name': '<ows_contactperson>',
            'email': '<ows_contactelectronicmailaddress>',
            'phone': '<ows_contactvoicetelephone>',
            'facsimile': '<ows_contactfacsimiletelephone>',
            # 'homepage': '<ows_onlineresource>',
            'address': '<ows_address>',
            'city': '<ows_city>',
            'postcode': '<ows_postcode>',
        }
        for key, value in mapping.items():
            if settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'][key]:
                map_file_string = map_file_string.replace(
                    value, settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'][key])
        # Alternativer Versuch das SQL aus django generieren zu lassen
        #
        # offengelegte_plaene = BPlan.objects.filter(beteiligungen__end_datum__lte=timezone.now()).filter(beteiligungen__bekanntmachung_datum__gte=timezone.now()).only('geltungsbereich', 'name','id')
        # offengelegte_plaene = BPlan.objects.all().only('geltungsbereich', 'name','id')
        # print(str(offengelegte_plaene.query))
        # TODO - check warum es bei der Definition des SQL durch Django Unterschiede zum fest vorgegebenen SQL gibt ...
        # print(str(connection.vendor))
        # Der Stichtag fuer das Verfahrensfenster kommt aus Django und nicht aus der
        # DB: bekanntmachung_datum und end_datum sind date-Spalten. Gegen now()
        # gerechnet (PostGIS) stand die Mitternacht des Tages gegen den laufenden
        # Zeitpunkt — ein Verfahren, das heute endet, war auf PostGIS auf der Karte
        # unsichtbar, obwohl dieselben Filter in der Beteiligungsliste es zeigen.
        # date() bei SpatiaLite antwortet ausserdem in UTC, nicht in der Ortszeit.
        # views/beteiligung.py rechnet mit demselben Stichtag (timezone.localdate()).
        stichtag = timezone.localdate().isoformat()
        if connection.vendor == "sqlite":
            # print('sqlite used')
            datastring_point = """select st_centroid(geltungsbereich), xplanung_light_bplan.id as plan_id, 'bplan_' || xplanung_light_bplan.id as plan_schluessel, '{base_uri}' as base_uri from xplanung_light_bplan inner join xplanung_light_bplanbeteiligung on
                        xplanung_light_bplan.id = xplanung_light_bplanbeteiligung.bplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
                        union
                        select st_centroid(geltungsbereich), xplanung_light_fplan.id as plan_id, 'fplan_' || xplanung_light_fplan.id as plan_schluessel, '{base_uri}' as base_uri from xplanung_light_fplan inner join xplanung_light_fplanbeteiligung on
                        xplanung_light_fplan.id = xplanung_light_fplanbeteiligung.fplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
            """.format(base_uri=base_uri, stichtag=stichtag)
            datastring_polygon = """select geltungsbereich, xplanung_light_bplan.id as plan_id, 'bplan_' || xplanung_light_bplan.id as plan_schluessel, typ, 'bplan' as plantyp, name, planart, bekanntmachung_datum, end_datum, start_datum, publikation_internet, '{base_uri}' as base_uri from xplanung_light_bplan inner join xplanung_light_bplanbeteiligung on
                        xplanung_light_bplan.id = xplanung_light_bplanbeteiligung.bplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
                        union
                        select geltungsbereich, xplanung_light_fplan.id as plan_id, 'fplan_' || xplanung_light_fplan.id as plan_schluessel, typ, 'fplan' as plantyp, name, planart, bekanntmachung_datum, end_datum, start_datum, publikation_internet, '{base_uri}' as base_uri from xplanung_light_fplan inner join xplanung_light_fplanbeteiligung on
                        xplanung_light_fplan.id = xplanung_light_fplanbeteiligung.fplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
            """.format(base_uri=base_uri, stichtag=stichtag)
        if connection.vendor == "postgresql":
            datastring_point = """select st_centroid(geltungsbereich) as geom, xplanung_light_bplan.id as plan_id, 'bplan_' || xplanung_light_bplan.id as plan_schluessel, '{base_uri}' as base_uri from xplanung_light_bplan inner join xplanung_light_bplanbeteiligung on
                        xplanung_light_bplan.id = xplanung_light_bplanbeteiligung.bplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
                        union
                        select st_centroid(geltungsbereich) as geom, xplanung_light_fplan.id as plan_id, 'fplan_' || xplanung_light_fplan.id as plan_schluessel, '{base_uri}' as base_uri from xplanung_light_fplan inner join xplanung_light_fplanbeteiligung on
                        xplanung_light_fplan.id = xplanung_light_fplanbeteiligung.fplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
            """.format(base_uri=base_uri, stichtag=stichtag)
            datastring_polygon = """select geltungsbereich as geom, xplanung_light_bplan.id as plan_id, 'bplan_' || xplanung_light_bplan.id as plan_schluessel, typ, 'bplan' as plantyp, name, planart, bekanntmachung_datum, end_datum, start_datum, publikation_internet, '{base_uri}' as base_uri from xplanung_light_bplan inner join xplanung_light_bplanbeteiligung on
                        xplanung_light_bplan.id = xplanung_light_bplanbeteiligung.bplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
                        union
                        select geltungsbereich as geom, xplanung_light_fplan.id as plan_id, 'fplan_' || xplanung_light_fplan.id as plan_schluessel, typ, 'fplan' as plantyp, name, planart, bekanntmachung_datum, end_datum, start_datum, publikation_internet, '{base_uri}' as base_uri from xplanung_light_fplan inner join xplanung_light_fplanbeteiligung on
                        xplanung_light_fplan.id = xplanung_light_fplanbeteiligung.fplan_id where public = true
                        and bekanntmachung_datum <= '{stichtag}' and end_datum >= '{stichtag}'
            """.format(base_uri=base_uri, stichtag=stichtag)

        if connection.vendor == "postgresql":
            # Die Unterrabfrage vereinigt BPlan- und FPlan-Geometrien in der Spalte
            # 'geom'. Beide Felder werden von den Modellen gleich definiert, und die
            # DATA-Klausel kann nur ein System nennen; gefragt wird darum nach der
            # BPlan-Spalte, deren SRID fuer beide gilt.
            # MapServer braucht ausserdem eine Spalte mit Zeilenkennungen, die ueber
            # die ganze Unterrabfrage eindeutig ist: BPlan und FPlan sind eigene
            # Tabellen, ihre id wiederholt sich — BPlan 7 und FPlan 7 waeren
            # MapServer-technisch dasselbe Objekt (GetFeatureInfo und gml:id
            # verwechseln sie). Die UNION fuehrt deshalb eine eigene Schluesselspalte
            # mit Praefix; plan_id bleibt unveraendert bestehen, die Vorlage
            # offenlagen.html verlinkt damit den Plan.
            datastring_polygon = postgis_data_klausel(
                "geom", datastring_polygon, eindeutige_spalte="plan_schluessel", modell=BPlan)
            datastring_point = postgis_data_klausel(
                "geom", datastring_point, eindeutige_spalte="plan_schluessel", modell=BPlan)
        # map_file_string = map_file_string.replace('<datastring>', str(offengelegte_plaene.query).replace('CAST (AsEWKB(', '').replace(') AS BLOB)', ''))
        map_file_string = map_file_string.replace(
            '<datastring_polygon>', datastring_polygon).replace('<datastring_point>', datastring_point)
        # CONNECTIONTYPE muss zur DATA-Klausel passen: die PostgreSQL-Fassung ist
        # mit 'geom from (...) as foo using unique ... using srid=...' für den
        # POSTGIS-Treiber geschrieben, die OGR-Lesart versteht davon nichts. Der
        # Typ stand hier fest auf OGR, also konnte MapServer auf PostGIS keine
        # der beiden Ebenen öffnen.
        verbindungstyp = "POSTGIS" if connection.vendor == "postgresql" else "OGR"
        map_file_string = map_file_string.replace(
            '<connection_type>', verbindungstyp).replace('<connection>', connection_string)
        # print(map_file_string)
    # Die Konfiguration wird einmalig beim Start erzeugt — AppConfig.ready()
    config = apps.get_app_config('xplanung_light')
    if config.mapserver_config:
        map_obj = mapscript.msLoadMapFromString(
            map_file_string, str(settings.BASE_DIR) + "/", config.mapserver_config)
    else:
        map_obj = mapscript.msLoadMapFromString(
            map_file_string, str(settings.BASE_DIR) + "/")
    """
    mapserver_version = mapscript.msGetVersionInt()
    if mapserver_version >= 80000:
        # 1. Wir erstellen eine temporäre Dummy-Konfiguration auf der Festplatte
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.conf') as tmp:
            tmp.write("CONFIG\nEND")
            tmp_path = tmp.name
        # 2. MapServer mitteilen, wo die globale Konfiguration liegt
        os.environ['MAPSERVER_CONFIG_FILE'] = tmp_path
        mapserverConfig = mapscript.configObj()
        map_obj = mapscript.msLoadMapFromString(
            map_file_string, str(settings.BASE_DIR) + "/", mapserverConfig)
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    else:
        map_obj = mapscript.msLoadMapFromString(
            map_file_string, str(settings.BASE_DIR) + "/")
    """
    mapscript.msIO_installStdoutToBuffer()
    dispatch_status = map_obj.OWSDispatch(req)
    if dispatch_status != mapscript.MS_SUCCESS:
        if dispatch_status == mapscript.MS_DONE:
            return HttpResponse("No valid OWS Request!")
        if dispatch_status == mapscript.MS_FAILURE:
            return HttpResponse("No valid OWS Request not successfully processed!")
    content_type = mapscript.msIO_stripStdoutBufferContentType()
    mapscript.msIO_stripStdoutBufferContentHeaders()
    result = mapscript.msIO_getStdoutBufferBytes()
    response_headers = [('Content-Type', content_type),
                        ('Content-Length', str(len(result)))]
    assert int(response_headers[1][1]) > 0
    http_response = HttpResponse(result)
    http_response['Content-Type'] = content_type
    http_response['Content-Length'] = str(len(result))
    # '*' ohne Konfiguration, siehe obergrenzen.cors_erlaubnis
    http_response['Access-Control-Allow-Origin'] = cors_erlaubnis(request)
    return http_response


def ows_bplan_overview(request, pk: int, plan_typ='bplan'):
    """
    WMS für die Detailanzeige der Lage eines einzelnen Plans
    """
    plan = get_object_or_404(FPlan if plan_typ == 'fplan' else BPlan, pk=pk)
    qs = parse_qs(request.META['QUERY_STRING'])
    req = mapscript.OWSRequest()
    # SLD/SLD_BODY bleiben draußen: MapServer würde die URL selbst abrufen
    verwerfe_ows_schreibparameter(qs)
    for k, v in qs.items():
        req.setParameter(k, ','.join(v))
    map_file_string = ''
    # TODO: Check ob map_file_string schon im cache existiert - dann hieraus nehmen
    with open(os.path.join(str(settings.BASE_DIR), "xplanung_light/mapserver/mapfiles/overview.map")) as file:
        map_file_string = file.read()
        # Überschreiben der Online Resource
        if plan_typ == 'bplan':
            map_file_string = map_file_string.replace('<wms_onlineresource>', request.build_absolute_uri(
                reverse('bplan-overview-map', kwargs={"pk": pk})))
        if plan_typ == 'fplan':
            map_file_string = map_file_string.replace('<wms_onlineresource>', request.build_absolute_uri(
                reverse('fplan-overview-map', kwargs={"pk": pk})))
        # Erzeugen des Inline-Features wenn Plan public oder der Nutzer Admin des Plans ist.
        # Ansonsten wird eine Default-Geometrie aus den settings ausgeliefert.
        if not plan.public and not _is_plan_admin(request, plan):
            # Möglichkeit einfach den Extent als default value zu nehmen - oder einfacher
            # wkt = "MULTIPOLYGON (((6.0 48.0, 9.0 48.0, 9.0 52.0, 6.0 52.0, 6.0 48.0)))"
            # wkt = "MULTIPOLYGON ((({x1} {y1}, {x2} {y1}, {x2} {y2}, {x1} {y2}, {x1} {y1})))".format(
            #    x1=settings.LEAFLET_CONFIG['SPATIAL_EXTENT'][0], y1=settings.LEAFLET_CONFIG['SPATIAL_EXTENT'][1], x2=settings.LEAFLET_CONFIG['SPATIAL_EXTENT'][2], y2=settings.LEAFLET_CONFIG['SPATIAL_EXTENT'][3])
            # map_file_string = map_file_string.replace(
            #    '<wkt>', wkt.replace('SRID=4326;', ''))
            return HttpResponse('Forbidden',
                                status=401 if not request.user.is_authenticated else 403)
        else:
            wkt = str(plan.geltungsbereich)
            map_file_string = map_file_string.replace(
                '<wkt>', wkt.replace('SRID=4326;', ''))
            # geometry = OGRGeometry(str(plan.geltungsbereich), srs=4326)
            # wgs84_extent = geometry.extent
        # print(wgs84_extent)
        # Nutzung des Proxy, wenn in settings definiert - da verhält sich gunicorn wohl anders als runserver im Debug
        if settings.REQUESTS_PROXIES and 'http' in settings.REQUESTS_PROXIES.keys():
            # print('proxy set')
            # Get host, port
            proxy = urlsplit(settings.REQUESTS_PROXIES['http'])
            map_file_string = map_file_string.replace(
                '<proxy_host>', proxy.hostname)
            map_file_string = map_file_string.replace(
                '<proxy_port>', str(proxy.port))
        else:
            # print('proxy not set')
            # Löschen der Proxy-Konfigurationseinträge
            map_file_string = map_file_string.replace(
                '"wms_proxy_host" "<proxy_host>"', '')
            map_file_string = map_file_string.replace(
                '"wms_proxy_port" "<proxy_port>"', '')
            map_file_string = map_file_string.replace(
                '"wms_proxy_type" "http"', '')
    # Die Konfiguration wird einmalig beim Start erzeugt — AppConfig.ready()
    config = apps.get_app_config('xplanung_light')
    if config.mapserver_config:
        map_obj = mapscript.msLoadMapFromString(
            map_file_string, str(settings.BASE_DIR) + "/", config.mapserver_config)
    else:
        map_obj = mapscript.msLoadMapFromString(
            map_file_string, str(settings.BASE_DIR) + "/")
    mapscript.msIO_installStdoutToBuffer()
    # try:
    #    dispatch_status = map.OWSDispatch(req)
    # except:
    #    return HttpResponse("Fehler beim Mapserver aufgetreten!")
    dispatch_status = map_obj.OWSDispatch(req)
    if dispatch_status != mapscript.MS_SUCCESS:
        if dispatch_status == mapscript.MS_DONE:
            return HttpResponse("No valid OWS Request!")
        if dispatch_status == mapscript.MS_FAILURE:
            return HttpResponse("No valid OWS Request not successfully processed!")
    content_type = mapscript.msIO_stripStdoutBufferContentType()
    mapscript.msIO_stripStdoutBufferContentHeaders()
    result = mapscript.msIO_getStdoutBufferBytes()
    response_headers = [('Content-Type', content_type),
                        ('Content-Length', str(len(result)))]
    assert int(response_headers[1][1]) > 0
    http_response = HttpResponse(result)
    http_response['Content-Type'] = content_type
    http_response['Content-Length'] = str(len(result))
    return http_response


def ows_fplan_overview(request, pk: int, plan_typ='fplan'):
    """
    WMS für die Detailanzeige der Lage eines einzelnen Plans
    """
    return ows_bplan_overview(request, pk, plan_typ='fplan')


def geocodeBkg(request):
    """
    Geocoder BKG-Gazetteer
    """
    ALLOWED_PARAMS = {'query', 'count', 'bbox', 'filter'}
    url = settings.BKG_GEOCODER_CONFIG['base_url'] + \
        settings.BKG_GEOCODER_CONFIG['api_key'] + "/geosearch"
    params = {k: v for k, v in request.GET.items() if k in ALLOWED_PARAMS}
    params.setdefault('count', 20)
    try:
        if settings.REQUESTS_PROXIES:
            response = requests.get(
                url, params=params, timeout=5, proxies=settings.REQUESTS_PROXIES)
        else:
            response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
    except requests.RequestException:
        return HttpResponseBadRequest("Geocoding service unavailable")
    return JsonResponse(response.json(), safe=False)


def ows(request, pk: int):
    """
    OWS Proxy für den Mapserver, der per mapscript aufgerufen wird. Beim GetFeatureInfo wird in den Prozess eingegriffen und die HTML-Anzeige der Django Anwendung
    zurückgeliefert.
    """
    orga = get_object_or_404(AdministrativeOrganization, pk=pk)
    req = mapscript.OWSRequest()
    """
    req.setParameter( 'SERVICE', 'WMS' )
    req.setParameter( 'VERSION', '1.1.0' )
    req.setParameter( 'REQUEST', 'GetCapabilities' )
    """
    # print(request.META['QUERY_STRING'])
    qs = parse_qs(request.META['QUERY_STRING'])
    """
    Check ob eine GetFeatureInfo Anfrage gestellt wird. Falls das der Fall ist, greifen wir ein und grabben die IDs der zurückgelieferten Pläne heraus.
    ausgeliefert wird dann eine eigene HTML-Seite ;-) ...
    """
    is_featureinfo = False
    is_featureinfo_format_html = False
    for k, v in qs.items():
        if v[0].lower() == 'getfeatureinfo':
            is_featureinfo = True
        if k.lower() == 'info_format':
            if v[0] == 'text/html':
                is_featureinfo_format_html = True
    # FEATURE_COUNT des Clients auf die Obergrenze aus den Settings begrenzen,
    # damit der MapServer gar nicht erst eine Feature-Liste beliebiger Größe
    # liefert, die hier komplett geparst werden müsste
    # (XPLANUNG_LIGHT_CONFIG['getfeatureinfo_max_plaene']).
    kuerze_feature_count(qs, max_plaene_getfeatureinfo())
    # SLD/SLD_BODY bleiben draußen: MapServer würde die URL selbst abrufen
    verwerfe_ows_schreibparameter(qs)
    for k, v in qs.items():
        if is_featureinfo and k.lower() == 'info_format' and is_featureinfo_format_html:
            v[0] = 'application/vnd.ogc.gml'
        req.setParameter(k, ','.join(v))
    # print(req)
    # test wfs http://127.0.0.1:8000/organization/1/ows/?REQUEST=GetFeature&VERSION=1.1.0&SERVICE=wfs&typename=BPlan.0723507001.12
    # first variant - fast - 0.07 seconds
    # map = mapscript.mapObj( '/home/armin/devel/django/komserv2/test.map' )
    # alternative approach - read from file into string and then from string with special path - also fast - 0.1 seconds
    # with open('/home/armin/devel/django/komserv2/test.map') as file:
        # map_file_string = file.read()
    # map = mapscript.msLoadMapFromString(map_file_string, '/home/armin/devel/django/komserv2/')
    # next alternative - slowest - 1.1 seconds
    # mapfile = mappyfile.open("/home/armin/devel/django/komserv2/test.map")
    # map = mapscript.msLoadMapFromString(mappyfile.dumps(mapfile), '/home/armin/devel/django/komserv2/')
    # next alternative - load from dynamically generated mapfile ;-)
    mapfile_generator = MapfileGenerator()
    """
    Der Link auf die ISO-Metadaten pro Layer muss als absolute URL übergeben werden
    """
    if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
        metadata_uri = request.build_absolute_uri(reverse(
            'bplan-export-iso19139', kwargs={"pk": 1000000})).replace('http://', 'https://')
    else:
        metadata_uri = request.build_absolute_uri(
            reverse('bplan-export-iso19139', kwargs={"pk": 1000000}))
    # Mapfile wird zunächst für x Sekunden gecached, da der Bau und das Parsen über mappyfile sehr langsam ist
    if cache.get("mapfile_" + orga.ags):
        cache.touch("mapfile_" + orga.ags,
                    settings.XPLANUNG_LIGHT_CONFIG['mapfile_cache_duration_seconds'])
        mapfile = cache.get("mapfile_" + orga.ags)
    else:
        if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
            mapfile = mapfile_generator.generate_mapfile(pk, request.build_absolute_uri(
                reverse('ows', kwargs={"pk": pk})), metadata_uri).replace('http://', 'https://')
        else:
            mapfile = mapfile_generator.generate_mapfile(
                pk, request.build_absolute_uri(reverse('ows', kwargs={"pk": pk})), metadata_uri)
        cache.set("mapfile_" + orga.ags, mapfile,
                  settings.XPLANUNG_LIGHT_CONFIG['mapfile_cache_duration_seconds'])
    # print(mapfile)
    # Die Konfiguration wird einmalig beim Start erzeugt — AppConfig.ready()
    config = apps.get_app_config('xplanung_light')
    if config.mapserver_config:
        map_obj = mapscript.msLoadMapFromString(
            mapfile, str(settings.BASE_DIR) + "/", config.mapserver_config)
    else:
        map_obj = mapscript.msLoadMapFromString(
            mapfile, str(settings.BASE_DIR) + "/")
    mapscript.msIO_installStdoutToBuffer()
    dispatch_status = map_obj.OWSDispatch(req)
    if dispatch_status != mapscript.MS_SUCCESS:
        if dispatch_status == mapscript.MS_DONE:
            return HttpResponse("No valid OWS Request!")
        if dispatch_status == mapscript.MS_FAILURE:
            return HttpResponse("No valid OWS Request not successfully processed!")
    content_type = mapscript.msIO_stripStdoutBufferContentType()
    mapscript.msIO_stripStdoutBufferContentHeaders()
    result = mapscript.msIO_getStdoutBufferBytes()
    """
    Check ob eine GetFeatureInfo-Anfrage gestellt wurde und ob als Rückgabeformat html gesetzt wurde.
    In diesem Fall greifen wir in den Prozess ein und liefern das Ergebnis in Form eines Django-Views zurück.
    Damit haben wir alle Möglichkeiten eine pragmatische Anzeige der Informationen zu generieren.
    """
    # Einfaches Parsen der GML-Rückgabe des Mapservers um die IDs der zurückgelieferten Objekte abzugreifen
    if is_featureinfo and is_featureinfo_format_html:
        # print(result.decode('utf-8'))
        root = defused_ET.fromstring(result.decode('utf-8'))
        # Auslesen der BPläne für FPläne noch zu erweitern bzw. anzupassen.
        bplan_ids = root.findall(
            "./BPlan." + orga.ls + orga.ks + orga.gs + ".0_layer//id", None)
        bplan_id_list = []
        for id in bplan_ids:
            bplan_id_list.append(int(id.text))
        bplan_id_list_unique = list(dict.fromkeys(bplan_id_list))
        # print(bplan_id_list_unique)
        fplan_ids = root.findall(
            "./FPlan." + orga.ls + orga.ks + orga.gs + ".0_layer//id", None)
        fplan_id_list = []
        for fplan_id in fplan_ids:
            fplan_id_list.append(int(fplan_id.text))
        fplan_id_list_unique = list(dict.fromkeys(fplan_id_list))
        # print(fplan_id_list_unique)
        # https://stackoverflow.com/questions/45188800/how-can-i-set-query-parameter-dynamically-to-request-get-in-django
        if not request.GET._mutable:
            request.GET._mutable = True
            # TODO: Ggf. löschen aller vorherigen GET-Parameter
        # Setzen der ID-Filter-Parameter
        if len(bplan_id_list_unique) > 0:
            request.GET['bplan_id__in'] = (',').join(
                str(v) for v in bplan_id_list_unique)
        else:
            request.GET['bplan_id__in'] = ''
        if len(fplan_id_list_unique) > 0:
            request.GET['fplan_id__in'] = (',').join(
                str(v) for v in fplan_id_list_unique)
        else:
            request.GET['fplan_id__in'] = ''
        return views.xplan_html(pk=pk, request=request)
    # [('Content-Type', 'application/vnd.ogc.wms_xml; charset=UTF-8'), ('Content-Length', '11385')]
    response_headers = [('Content-Type', content_type),
                        ('Content-Length', str(len(result)))]
    assert int(response_headers[1][1]) > 0
    http_response = HttpResponse(result)
    http_response['Content-Type'] = content_type
    http_response['Content-Length'] = str(len(result))
    # CORS-Wert: '*' ohne Konfiguration, sonst der erlaubte Origin
    # (obergrenzen.cors_erlaubnis, XPLANUNG_LIGHT_CORS_ERLAUBTE_HOSTS)
    http_response['Access-Control-Allow-Origin'] = cors_erlaubnis(request)
    return http_response


def ows_all_orgas_xplan(request, plantyp: str):
    """
    OWS Proxy für den Mapserver, der per mapscript aufgerufen wird. Beim GetFeatureInfo wird in den Prozess eingegriffen und die HTML-Anzeige der Django Anwendung
    zurückgeliefert.
    """
    # orga = AdministrativeOrganization.objects.get(pk=pk)
    req = mapscript.OWSRequest()
    """
    req.setParameter( 'SERVICE', 'WMS' )
    req.setParameter( 'VERSION', '1.1.0' )
    req.setParameter( 'REQUEST', 'GetCapabilities' )
    """
    # print(request.META['QUERY_STRING'])
    qs = parse_qs(request.META['QUERY_STRING'])
    """
    Check ob eine GetFeatureInfo Anfrage gestellt wird. Falls das der Fall ist, greifen wir ein und grabben die IDs der zurückgelieferten Pläne heraus.
    ausgeliefert wird dann eine eigene HTML-Seite ;-) ...
    """
    is_featureinfo = False
    is_featureinfo_format_html = False
    for k, v in qs.items():
        if v[0].lower() == 'getfeatureinfo':
            is_featureinfo = True
        if k.lower() == 'info_format':
            if v[0] == 'text/html':
                is_featureinfo_format_html = True
    # FEATURE_COUNT des Clients auf die Obergrenze aus den Settings begrenzen,
    # damit der MapServer gar nicht erst eine Feature-Liste beliebiger Größe
    # liefert, die hier komplett geparst werden müsste
    # (XPLANUNG_LIGHT_CONFIG['getfeatureinfo_max_plaene']).
    kuerze_feature_count(qs, max_plaene_getfeatureinfo())
    # SLD/SLD_BODY bleiben draußen: MapServer würde die URL selbst abrufen
    verwerfe_ows_schreibparameter(qs)
    for k, v in qs.items():
        if is_featureinfo and k.lower() == 'info_format' and is_featureinfo_format_html:
            v[0] = 'application/vnd.ogc.gml'
        req.setParameter(k, ','.join(v))
    # print(req)
    # test wfs http://127.0.0.1:8000/organization/1/ows/?REQUEST=GetFeature&VERSION=1.1.0&SERVICE=wfs&typename=BPlan.0723507001.12
    # first variant - fast - 0.07 seconds
    # map = mapscript.mapObj( '/home/armin/devel/django/komserv2/test.map' )
    # alternative approach - read from file into string and then from string with special path - also fast - 0.1 seconds
    # with open('/home/armin/devel/django/komserv2/test.map') as file:
        # map_file_string = file.read()
    # map = mapscript.msLoadMapFromString(map_file_string, '/home/armin/devel/django/komserv2/')
    # next alternative - slowest - 1.1 seconds
    # mapfile = mappyfile.open("/home/armin/devel/django/komserv2/test.map")
    # map = mapscript.msLoadMapFromString(mappyfile.dumps(mapfile), '/home/armin/devel/django/komserv2/')
    # next alternative - load from dynamically generated mapfile ;-)
    mapfile_generator = MapfileGenerator()
    """
    Der Link auf die ISO-Metadaten pro Layer muss als absolute URL übergeben werden
    TODO - anzupassen für die Layer aller Pläne
    """
    if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
        metadata_uri = request.build_absolute_uri(reverse(
            'bplan-export-iso19139', kwargs={"pk": 1000000})).replace('http://', 'https://')
    else:
        metadata_uri = request.build_absolute_uri(
            reverse('bplan-export-iso19139', kwargs={"pk": 1000000}))
    # Mapfile wird zunächst für x Sekunden gecached, da der Bau und das Parsen über mappyfile sehr langsam ist
    if cache.get("mapfile_all_orgas_" + plantyp):
        cache.touch("mapfile_all_orgas_" + plantyp,
                    settings.XPLANUNG_LIGHT_CONFIG['mapfile_cache_duration_seconds'])
        mapfile = cache.get("mapfile_all_orgas_" + plantyp)
    else:
        if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
            mapfile = mapfile_generator.generate_mapfile_all_orgas_xplan(request.build_absolute_uri(reverse(
                'plan-map', kwargs={'plantyp': plantyp})), metadata_uri, plantyp=plantyp).replace('http://', 'https://')
        else:
            mapfile = mapfile_generator.generate_mapfile_all_orgas_xplan(request.build_absolute_uri(
                reverse('plan-map', kwargs={'plantyp': plantyp})), metadata_uri, plantyp=plantyp)
        cache.set("mapfile_all_orgas_" + plantyp, mapfile,
                  settings.XPLANUNG_LIGHT_CONFIG['mapfile_cache_duration_seconds'])
    # print(mapfile)
    # Die Konfiguration wird einmalig beim Start erzeugt — AppConfig.ready()
    config = apps.get_app_config('xplanung_light')
    if config.mapserver_config:
        map_obj = mapscript.msLoadMapFromString(
            mapfile, str(settings.BASE_DIR) + "/", config.mapserver_config)
    else:
        map_obj = mapscript.msLoadMapFromString(
            mapfile, str(settings.BASE_DIR) + "/")
    mapscript.msIO_installStdoutToBuffer()
    dispatch_status = map_obj.OWSDispatch(req)
    if dispatch_status != mapscript.MS_SUCCESS:
        if dispatch_status == mapscript.MS_DONE:
            return HttpResponse("No valid OWS Request!")
        if dispatch_status == mapscript.MS_FAILURE:
            return HttpResponse("No valid OWS Request not successfully processed!")
    content_type = mapscript.msIO_stripStdoutBufferContentType()
    mapscript.msIO_stripStdoutBufferContentHeaders()
    result = mapscript.msIO_getStdoutBufferBytes()
    """
    Check ob eine GetFeatureInfo-Anfrage gestellt wurde und ob als Rückgabeformat html gesetzt wurde.
    In diesem Fall greifen wir in den Prozess ein und liefern das Ergebnis in Form eines Django-Views zurück.
    Damit haben wir alle Möglichkeiten eine pragmatische Anzeige der Informationen zu generieren.
    """
    # Einfaches Parsen der GML-Rückgabe des Mapservers um die IDs der zurückgelieferten Objekte abzugreifen
    if is_featureinfo and is_featureinfo_format_html:
        # print(result.decode('utf-8'))
        root = defused_ET.fromstring(result.decode('utf-8'))
        # Auslesen der BPläne für FPläne noch zu erweitern bzw. anzupassen.
        bplan_ids = root.findall("./bplan_layer//id", None)
        bplan_id_list = []
        for id in bplan_ids:
            bplan_id_list.append(int(id.text))
        bplan_id_list_unique = list(dict.fromkeys(bplan_id_list))
        # print(bplan_id_list_unique)
        fplan_ids = root.findall("./fplan_layer//id", None)
        fplan_id_list = []
        for fplan_id in fplan_ids:
            fplan_id_list.append(int(fplan_id.text))
        fplan_id_list_unique = list(dict.fromkeys(fplan_id_list))
        # print(fplan_id_list_unique)
        # https://stackoverflow.com/questions/45188800/how-can-i-set-query-parameter-dynamically-to-request-get-in-django
        if not request.GET._mutable:
            request.GET._mutable = True
            # TODO: Ggf. löschen aller vorherigen GET-Parameter
        # Setzen der ID-Filter-Parameter
        if len(bplan_id_list_unique) > 0:
            request.GET['bplan_id__in'] = (',').join(
                str(v) for v in bplan_id_list_unique)
        else:
            request.GET['bplan_id__in'] = ''
        if len(fplan_id_list_unique) > 0:
            request.GET['fplan_id__in'] = (',').join(
                str(v) for v in fplan_id_list_unique)
        else:
            request.GET['fplan_id__in'] = ''
        return views.xplan_html(pk=None, request=request)
    # [('Content-Type', 'application/vnd.ogc.wms_xml; charset=UTF-8'), ('Content-Length', '11385')]
    response_headers = [('Content-Type', content_type),
                        ('Content-Length', str(len(result)))]
    assert int(response_headers[1][1]) > 0
    http_response = HttpResponse(result)
    http_response['Content-Type'] = content_type
    http_response['Content-Length'] = str(len(result))
    # CORS-Wert: '*' ohne Konfiguration, sonst der erlaubte Origin
    # (obergrenzen.cors_erlaubnis, XPLANUNG_LIGHT_CORS_ERLAUBTE_HOSTS)
    http_response['Access-Control-Allow-Origin'] = cors_erlaubnis(request)
    return http_response


def vg_list(request):
    verbandsgemeinden = AdministrativeOrganization.objects.filter(
        gs='000').exclude(vs='00').only('id', 'name')
    return render(request, "xplanung_light/verbandsgemeinden.html", {"verbandsgemeinden": verbandsgemeinden})


def childs_map(request, pk: int):
    orga = get_object_or_404(AdministrativeOrganization, pk=pk)
    ortsgemeinden = AdministrativeOrganization.objects.none()
    geojson = {"type": "FeatureCollection", "features": []}
    if orga.gs == '000' and not orga.vs == '00':
        # print("Verbandsgemeinde gefunden!")
        # alle Gemeinden der VG laden
        # https://dakdeniz.medium.com/increase-django-geojson-serialization-performance-7cd8cb66e366
        # ortsgemeinden = AdministrativeOrganization.objects.filter(ls=orga.ls, ks=orga.ks, vs=orga.vs). exclude(gs='000').annotate(geojson=AsGeoJSON('geometry'))
        ortsgemeinden = AdministrativeOrganization.objects.filter(
            ls=orga.ls, ks=orga.ks, vs=orga.vs). exclude(gs='000')
        # print(len(ortsgemeinden))
        # for ortsgemeinde in ortsgemeinden:
        #    print(ortsgemeinde.name + " - " + ortsgemeinde.gs)
        # for postgres there is a good hint at:
        # https://gist.github.com/bahoo/fca19de157fde5bb34b30dea8f1352d8
        # https://stackoverflow.com/questions/48040545/how-to-do-performance-optimization-while-serializing-lots-of-geodjango-geometry
        """
        geojson = json.loads(
            serialize("geojson", ortsgemeinden, fields=["id", "name"], geometry_field='geometry')
        )
        """
        # Alternativ alle features in eine Collection überführen
        featurecollection = {}
        featurecollection['type'] = "FeatureCollection"
        featurecollection['crs'] = {}
        featurecollection['crs']['type'] = "name"
        featurecollection['crs']['properties'] = {}
        featurecollection['crs']['properties']['name'] = "EPSG:4326"
        featurecollection['features'] = []

        for ortsgemeinde in ortsgemeinden:
            # feature = json.loads(ortsgemeinde.geojson)
            feature = {}
            feature['type'] = "Feature"
            feature['id'] = ortsgemeinde.id
            feature['properties'] = {}
            feature['properties']['name'] = ortsgemeinde.name
            # feature['geometry'] = json.loads(ortsgemeinde.geojson)
            # Alternativ - geometry über geos vereinfachen ;-)
            geosgeometry = GEOSGeometry(ortsgemeinde.geometry)
            feature['geometry'] = json.loads(
                geosgeometry.simplify(0.0005).json)
            # feature['geometry'] = json.loads(geosgeometry.json)
            featurecollection['features'].append(feature)
        geojson = featurecollection

    """
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # TODO: Anstatt object_list.data vlt. table.data? ... - dann haben wir mehr Einfluss auf die Darstellung im Leaflet Client
        #print(len(context['table'].page.object_list.data))
        #for obj in context['table'].page.object_list.data:
        #    print(obj.bbox)
        context["markers"] = json.loads(
            serialize("geojson", context['table'].page.object_list.data, fields=["id", "name", "pk", "planart"], geometry_field='geltungsbereich')
        )
    """
    return render(request, "xplanung_light/orga_childs_map.html", {"orga": orga, "ortsgemeinden": ortsgemeinden, "geojson": geojson})


@login_required
def bplan_import(request):
    if request.method == "POST":
        form = BPlanImportForm(request.POST, request.FILES)
        # print("bplan_import: form rendered")
        if form.is_valid():
            # print("bplan_import: form valid")
            # https://stackoverflow.com/questions/44722885/reading-inmemoryuploadedfile-twice
            # pointer muss auf Dateianfang gesetzt sein!
            request.FILES['file'].seek(0)
            xplanung = XPlanung(request.FILES["file"])
            # import xml file after prevalidation - check is done, if object already exists
            overwrite = form.cleaned_data['confirm']
            # TODO check ob user admin einer der Gemeinden den Plans ist!
            if request.user.is_superuser == False:
                orgas = xplanung.get_orgas()
                if orgas == []:
                    messages.error(
                        request, 'Im GML konnte keine Organisation gefunden werden - prüfen sie die Datei oder wenden sie sich an den Administrator!')
                    form = BPlanImportForm()
                    return render(request, "xplanung_light/bplan_import.html", {"form": form})
                user_orga_admin = []
                for gemeinde in orgas:
                    user_is_admin = False
                    for user in gemeinde.admin_orga_users.all():
                        if user.user == request.user and user.is_admin:
                            user_is_admin = True
                    user_orga_admin.append(user_is_admin)
                if all(user_orga_admin) == False or user_orga_admin == []:
                    messages.error(
                        request, 'Nutzer ist nicht Administrator aller Gemeinden im XPlan-GML Dokument - Plan kann nicht importiert werden - bitte wenden sie sich an den Administrator!')
                    form = BPlanImportForm()
                    return render(request, "xplanung_light/bplan_import.html", {"form": form})
            bplan_created = xplanung.import_plan(
                overwrite=overwrite, plan_typ='bplan')
            if bplan_created == False:
                messages.error(
                    request, 'Bebauungsplan ist schon vorhanden - bitte selektieren sie explizit \"Vorhandenen Plan überschreiben\"!')
                # extent form  with confirmation field!
                # https://amgcomputing.blogspot.com/2015/11/django-form-confirm-before-saving.html
                # reload form
                form = BPlanImportForm()
                return render(request, "xplanung_light/bplan_import.html", {"form": form})
            else:
                if overwrite:
                    messages.success(
                        request, 'Bebauungsplan wurde erfolgreich aktualisiert!')
                else:
                    messages.success(
                        request, 'Bebauungsplan wurde erfolgreich importiert!')
            # print("bplan_import: import done")
            return redirect(reverse('bplan-list'))
    else:
        # print("bplan_import: no post")
        form = BPlanImportForm()
    return render(request, "xplanung_light/bplan_import.html", {"form": form})


@login_required
def fplan_import(request):
    if request.method == "POST":
        form = FPlanImportForm(request.POST, request.FILES)
        # print("bplan_import: form rendered")
        if form.is_valid():
            # print("bplan_import: form valid")
            # https://stackoverflow.com/questions/44722885/reading-inmemoryuploadedfile-twice
            # pointer muss auf Dateianfang gesetzt sein!
            request.FILES['file'].seek(0)
            xplanung = XPlanung(request.FILES["file"])
            # import xml file after prevalidation - check is done, if object already exists
            overwrite = form.cleaned_data['confirm']
            # TODO check ob user admin einer der Gemeinden den Plans ist!
            if request.user.is_superuser == False:
                orgas = xplanung.get_orgas()
                if orgas == []:
                    messages.error(
                        request, 'Im GML konnte keine Organisation gefunden werden - prüfen sie die Datei oder wenden sie sich an den Administrator!')
                    form = FPlanImportForm()
                    return render(request, "xplanung_light/fplan_import.html", {"form": form})
                user_orga_admin = []
                for gemeinde in orgas:
                    user_is_admin = False
                    for user in gemeinde.admin_orga_users.all():
                        if user.user == request.user and user.is_admin:
                            user_is_admin = True
                    user_orga_admin.append(user_is_admin)
                if all(user_orga_admin) == False or user_orga_admin == []:
                    messages.error(
                        request, 'Nutzer ist nicht Administrator aller Gemeinden im XPlan-GML Dokument - Plan kann nicht importiert werden - bitte wenden sie sich an den Administrator!')
                    form = FPlanImportForm()
                    return render(request, "xplanung_light/fplan_import.html", {"form": form})
            fplan_created = xplanung.import_plan(
                overwrite=overwrite, plan_typ='fplan')

            if fplan_created == False:
                messages.error(
                    request, 'Flächennutzungsplan ist schon vorhanden - bitte selektieren sie explizit \"Vorhandenen Plan überschreiben\"!')
                # extent form  with confirmation field!
                # https://amgcomputing.blogspot.com/2015/11/django-form-confirm-before-saving.html
                # reload form
                form = FPlanImportForm()
                return render(request, "xplanung_light/fplan_import.html", {"form": form})
            else:
                if overwrite:
                    messages.success(
                        request, 'Flächennutzungsplan wurde erfolgreich aktualisiert!')
                else:
                    messages.success(
                        request, 'Flächennutzungsplan wurde erfolgreich importiert!')
            # print("bplan_import: import done")
            return redirect(reverse('fplan-list'))
    else:
        # print("bplan_import: no post")
        form = FPlanImportForm()
    return render(request, "xplanung_light/fplan_import.html", {"form": form})


@login_required
def bplan_import_archiv(request):
    if request.method == "POST":
        form = BPlanImportArchivForm(request.POST, request.FILES)
        if form.is_valid():
            # https://stackoverflow.com/questions/44722885/reading-inmemoryuploadedfile-twice
            # pointer muss auf Dateianfang gesetzt sein!
            request.FILES['file'].seek(0)
            xplanung = XPlanung(request.FILES["file"])
            # import xml file after prevalidation - check is done, if object already exists
            overwrite = form.cleaned_data['confirm']
            # TODO check ob user admin einer der Gemeinden den Plans ist!
            if request.user.is_superuser == False:
                orgas = xplanung.get_orgas()
                user_orga_admin = []
                if orgas == []:
                    messages.error(
                        request, 'Im GML konnte keine Organisation gefunden werden - prüfen sie die Datei oder wenden sie sich an den Administrator!')
                    form = BPlanImportArchivForm()
                    return render(request, "xplanung_light/bplan_import_archiv.html", {"form": form})
                for gemeinde in orgas:
                    user_is_admin = False
                    for user in gemeinde.admin_orga_users.all():
                        if user.user == request.user and user.is_admin:
                            user_is_admin = True
                    user_orga_admin.append(user_is_admin)
                if all(user_orga_admin) == False:
                    messages.error(
                        request, 'Nutzer ist nicht Administrator aller Gemeinden im XPlan-GML Dokument - Plan kann nicht importiert werden - bitte wenden sie sich an den Administrator!')
                    form = BPlanImportArchivForm()
                    return render(request, "xplanung_light/bplan_import_archiv.html", {"form": form})
            bplan_created = xplanung.import_plan_archiv(
                overwrite=overwrite, plan_typ='bplan')
            if bplan_created == False:
                messages.error(
                    request, 'Bebauungsplan ist schon vorhanden - bitte selektieren sie explizit \"Vorhandenen Plan überschreiben\"!')
                # extent form  with confirmation field!
                # https://amgcomputing.blogspot.com/2015/11/django-form-confirm-before-saving.html
                # reload form
                form = BPlanImportArchivForm()
                return render(request, "xplanung_light/bplan_import_archiv.html", {"form": form})
            else:
                if overwrite:
                    messages.success(
                        request, 'Bebauungsplan wurde erfolgreich aktualisiert!')
                else:
                    messages.success(
                        request, 'Bebauungsplan wurde erfolgreich importiert!')
            # print("bplan_import: import done")
            return redirect(reverse('bplan-list'))
    else:
        # print("bplan_import: no post")
        form = BPlanImportArchivForm()
    return render(request, "xplanung_light/bplan_import_archiv.html", {"form": form})


@login_required
def fplan_import_archiv(request):
    if request.method == "POST":
        form = FPlanImportArchivForm(request.POST, request.FILES)
        if form.is_valid():
            # https://stackoverflow.com/questions/44722885/reading-inmemoryuploadedfile-twice
            # pointer muss auf Dateianfang gesetzt sein!
            request.FILES['file'].seek(0)
            xplanung = XPlanung(request.FILES["file"])
            # import xml file after prevalidation - check is done, if object already exists
            overwrite = form.cleaned_data['confirm']
            # TODO check ob user admin einer der Gemeinden den Plans ist!
            if request.user.is_superuser == False:
                orgas = xplanung.get_orgas()
                user_orga_admin = []
                if orgas == []:
                    messages.error(
                        request, 'Im GML konnte keine Organisation gefunden werden - prüfen sie die Datei oder wenden sie sich an den Administrator!')
                    form = FPlanImportArchivForm()
                    return render(request, "xplanung_light/fplan_import_archiv.html", {"form": form})
                for gemeinde in orgas:
                    user_is_admin = False
                    for user in gemeinde.admin_orga_users.all():
                        if user.user == request.user and user.is_admin:
                            user_is_admin = True
                    user_orga_admin.append(user_is_admin)
                if all(user_orga_admin) == False:
                    messages.error(
                        request, 'Nutzer ist nicht Administrator aller Gemeinden im XPlan-GML Dokument - Plan kann nicht importiert werden - bitte wenden sie sich an den Administrator!')
                    form = FPlanImportArchivForm()
                    return render(request, "xplanung_light/fplan_import_archiv.html", {"form": form})
            plan_created = xplanung.import_plan_archiv(
                overwrite=overwrite, plan_typ='fplan')
            if plan_created == False:
                messages.error(
                    request, 'Flächennutzungsplan ist schon vorhanden - bitte selektieren sie explizit \"Vorhandenen Plan überschreiben\"!')
                # extent form  with confirmation field!
                # https://amgcomputing.blogspot.com/2015/11/django-form-confirm-before-saving.html
                # reload form
                form = FPlanImportArchivForm()
                return render(request, "xplanung_light/fplan_import_archiv.html", {"form": form})
            else:
                if overwrite:
                    messages.success(
                        request, 'Flächennutzungsplan wurde erfolgreich aktualisiert!')
                else:
                    messages.success(
                        request, 'Flächennutzungsplan wurde erfolgreich importiert!')
            # print("bplan_import: import done")
            return redirect(reverse('fplan-list'))
    else:
        # print("bplan_import: no post")
        form = FPlanImportArchivForm()
    return render(request, "xplanung_light/fplan_import_archiv.html", {'form': form,
                                                                       'user_is_admin': request.user_is_admin,
                                                                       'user_is_toeb_reporter': request.user_is_toeb_reporter,
                                                                       }
                  )


def aggregates(request):
    # context = {
    #    "user_is_admin": request.user_is_admin,
    #    "user_is_toeb_reporter": request.is_toeb_reporter,
    # }
    return render(request, "xplanung_light/aggregates.html")


def datenschutz(request):
    # Lade die aktuellen Informationen bezüglich des Datenschutzes und der Nutzungsbedingungen
    today = datetime.datetime.now().date()
    consent_options = ConsentOption.objects.filter(
        obsolete=False, mandatory=True, valid_from__lte=today, valid_until__gte=today, type='application')
    return render(request, "xplanung_light/datenschutz.html", {'consent_options': consent_options,
                                                               'user_is_admin': request.user_is_admin,
                                                               'user_is_toeb_reporter': request.user_is_toeb_reporter,
                                                               }
                  )


def impressum(request):
    # Lade die aktuellen Informationen aus den Metadaten zu den Diensten - Provider Informationen aus den settings
    # Verantwortliche Organisation
    responsible_organisation = {}
    responsible_organisation['name'] = settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['organization_name']
    responsible_organisation['phone'] = settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['phone']
    responsible_organisation['email'] = settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['email']
    return render(request, "xplanung_light/impressum.html", {'orga_info': responsible_organisation,
                                                             'user_is_admin': request.user_is_admin,
                                                             'user_is_toeb_reporter': request.user_is_toeb_reporter,
                                                             }
                  )


def home(request):
    # The attributes are already attached by the middleware
    # context = {
    #    "user_is_admin": request.user_is_admin,
    #    "user_is_toeb_reporter": request.is_toeb_reporter
    # }
    # Lade alle Informationen zu den vorhandenen Daten für das Dashboard
    bplan_info = {}
    fplan_info = {}
    orga_info = {}
    beteiligungen_info = {}
    # Initiale querysets
    bplan_qs = BPlan.objects.only('id')
    fplan_qs = FPlan.objects.only('id')
    orga_qs = AdministrativeOrganization.objects.only('id')
    bplan_beteiligungen_qs = BPlanBeteiligung.objects.only('id')
    fplan_beteiligungen_qs = FPlanBeteiligung.objects.only('id')

    bplan_info['all_public_objects'] = bplan_qs.filter(
        public=True).distinct().count()
    fplan_info['all_public_objects'] = fplan_qs.filter(
        public=True).distinct().count()

    # Filtern der querysets auf nicht anonyme Nutzer die kein Administrator sind (my...)
    if not request.user.is_superuser and request.user.is_anonymous == False:
        orga_qs = orga_qs.filter(
            admin_orga_users__user=request.user, admin_orga_users__is_admin=True)
        bplan_qs = bplan_qs.filter(
            gemeinde__admin_orga_users__user=request.user, gemeinde__admin_orga_users__is_admin=True)
        fplan_qs = fplan_qs.filter(
            gemeinde__admin_orga_users__user=request.user, gemeinde__admin_orga_users__is_admin=True)
        bplan_beteiligungen_qs = bplan_beteiligungen_qs.filter(
            bplan__gemeinde__admin_orga_users__user=request.user, bplan__gemeinde__admin_orga_users__is_admin=True)
        fplan_beteiligungen_qs = fplan_beteiligungen_qs.filter(
            fplan__gemeinde__admin_orga_users__user=request.user, fplan__gemeinde__admin_orga_users__is_admin=True)

    plan_orga_qs = orga_qs.annotate(count_plan=Count(
        'bplan', distinct=True) + Count('fplan', distinct=True)).filter(count_plan__gt=0)
    plan_orga_public_qs = orga_qs.annotate(count_plan=Count('bplan', distinct=True, filter=Q(
        bplan__public=True)) + Count('fplan', distinct=True, filter=Q(fplan__public=True))).filter(count_plan__gt=0)

    bplan_info['all_objects'] = bplan_qs.distinct().count()
    fplan_info['all_objects'] = fplan_qs.distinct().count()

    bplan_info['public_objects'] = bplan_qs.filter(
        public=True).distinct().count()
    fplan_info['public_objects'] = fplan_qs.filter(
        public=True).distinct().count()

    count_bplan_beteiligungen = bplan_beteiligungen_qs.distinct().count()
    count_fplan_beteiligungen = fplan_beteiligungen_qs.distinct().count()
    # "laufende Verfahren" ist ein Datumsvergleich, kein Zeitstempelvergleich — dasselbe
    # Fenster wie in den Beteiligungslisten und in der Karte (views.ows_beteiligungen)
    stichtag = timezone.localdate()
    count_actual_bplan_beteiligungen = bplan_beteiligungen_qs.filter(
        bplan__public=True, end_datum__gte=stichtag,
        bekanntmachung_datum__lte=stichtag).only('id').distinct().count()
    count_actual_fplan_beteiligungen = fplan_beteiligungen_qs.filter(
        fplan__public=True, end_datum__gte=stichtag,
        bekanntmachung_datum__lte=stichtag).only('id').distinct().count()
    beteiligungen_info['all_objects'] = count_fplan_beteiligungen + \
        count_bplan_beteiligungen
    beteiligungen_info['actual_public_objects'] = count_actual_fplan_beteiligungen + \
        count_actual_bplan_beteiligungen

    orga_info['all_objects'] = orga_qs.only('id').distinct().count()
    orga_info['objects_with_plans'] = plan_orga_qs.distinct().count()
    orga_info['objects_with_public_plans'] = plan_orga_public_qs.distinct().count()

    # Für den anonymen Benutzer sind nur die publizierten Verfahren sichtbar!
    # if request.user.is_anonymous == True:
    # bplan_info['public_objects'] = BPlan.objects.filter(public=True).only('id').count()
    # fplan_info['public_objects']  = FPlan.objects.filter(public=True).only('id').count()
    # orga_info['public_objects']  = AdministrativeOrganization.filter(public=True).objects.only('id').count()

    return render(request, "xplanung_light/home.html", {'bplan_info': bplan_info,
                                                        'fplan_info': fplan_info,
                                                        'orga_info': orga_info,
                                                        'beteiligungen_info': beteiligungen_info,
                                                        'user_is_admin': request.user_is_admin,
                                                        'user_is_toeb_reporter': request.user_is_toeb_reporter,
                                                        }
                  )


def bauleitplanung_orga_html(request, pk: int):
    orga = get_object_or_404(AdministrativeOrganization, id=pk)
    bplaene = BPlan.objects.filter(
        public=True, gemeinde__id=pk, inkrafttretens_datum__lte=timezone.now())
    fplaene = FPlan.objects.filter(
        public=True, gemeinde__id=pk, wirksamkeits_datum__lte=timezone.now())
    # "laufende Verfahren" — derselbe Datumsvergleich wie in den Beteiligungslisten
    # und in der Karte (views.ows_beteiligungen)
    stichtag = timezone.localdate()
    beteiligungen_bplaene = BPlanBeteiligung.objects.distinct().filter(
        bplan__gemeinde__id=pk, bplan__public=True
    ).filter(
        end_datum__gte=stichtag,
        bekanntmachung_datum__lte=stichtag
    ).annotate(
        xplan_name=F('bplan__name'),
        xplan_id=F('bplan__id'),
        plantyp=Value('BPlan'),
        geltungsbereich=F('bplan__geltungsbereich'),  # ).distinct()
        beteiligung_typ=F('typ')
    ).annotate(
        # TODO check warum filter nicht zieht...
        confirmed_comments=Count('comments', distinct=True, filter=Q(
            comments__approved=True, comments__withdrawn=False))
    ).distinct()
    beteiligungen_fplaene = FPlanBeteiligung.objects.filter(
        fplan__gemeinde__id=pk, fplan__public=True
    ).filter(
        end_datum__gte=stichtag,
        bekanntmachung_datum__lte=stichtag
    ).annotate(
        xplan_name=F('fplan__name'),
        xplan_id=F('fplan__id'),
        plantyp=Value('FPlan'),
        geltungsbereich=F('fplan__geltungsbereich'),  # ).distinct()
        beteiligung_typ=F('typ')
    ).annotate(
        confirmed_comments=Count('comments', distinct=True, filter=Q(
            comments__approved=True, comments__withdrawn=False))
    ).distinct()
    # https://pythonguides.com/union-operation-on-models-django/
    beteiligungen_qs = beteiligungen_bplaene.union(
        beteiligungen_fplaene).order_by('end_datum')
    other_info = {}
    other_info['today'] = datetime.date.today()
    # for beteiligung in beteiligungen_qs:
    #    print(str(beteiligung.id) + " - " + beteiligung.xplan_name)
    # print(beteiligung.geltungsbereich)
    return render(request, "xplanung_light/bauleitplanung_orga_list.html", {'orga': orga,
                                                                            'beteiligungen': beteiligungen_qs,
                                                                            'bplaene': bplaene,
                                                                            'fplaene': fplaene,
                                                                            'other_info': other_info,
                                                                            'user_is_admin': request.user_is_admin,
                                                                            'user_is_toeb_reporter': request.user_is_toeb_reporter,
                                                                            }
                  )


def about(request):
    return render(request, "xplanung_light/about.html", {'user_is_admin': request.user_is_admin,
                                                         'user_is_toeb_reporter': request.user_is_toeb_reporter,
                                                         }
                  )


@login_required
def version(request):
    from django.core import management
    from io import StringIO
    ausgabe = StringIO()
    management.call_command("versionsstand", json=True, stdout=ausgabe)
    return render(request, "xplanung_light/version.html", {
        "angaben": json.loads(ausgabe.getvalue()),
        "user_is_admin": request.user_is_admin,
        "user_is_toeb_reporter": request.user_is_toeb_reporter,
    })

# https://dev.to/balt1794/registration-page-using-usercreationform-django-part-1-21j7


def register(request):
    if request.method != 'POST':
        form = RegistrationForm()
    else:
        form = RegistrationForm(request.POST)
        if form.is_valid():
            # form.save()
            user = form.save()
            # Kein Auto-Login: das Konto ist inaktiv, bis die Adresse bestätigt wurde
            mail_gesendet = sende_aktivierungsmail(request, user)
            return render(request, 'registration/register_done.html', {
                'mail_gesendet': mail_gesendet,
                'metadata_contact': settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'],
            })
        else:
            # print('form is invalid')
            pass
    context = {'form': form}
    return render(request, 'registration/register.html', context)


"""
Neue Funktionen zur Steuerung der Abgabe von Stellungnahmen - nach Sicherheitshinweisen sollen die nur noch über POST laufen!
Claude-Lösung 2026-11-04
"""
"""
Funktionen für die Steuerung der Abgabe von Stellungnahmen - insbesondere durch Gast-Nutzer
"""

_BEITRAG_MODELLE = {
    'bplan': BPlanBeteiligungBeitrag,
    'fplan': FPlanBeteiligungBeitrag,
}

# Zustandsändernde Aktionen auf einem Beitrag (Stellungnahme).
# Jede Aktion setzt genau ein Feld auf einen Zielwert.
_BEITRAG_AKTIONEN = {
    'activate': {
        'feld': 'approved',
        'wert': True,
        'titel': 'Stellungnahme aktivieren',
        'frage': 'Möchten Sie diese Stellungnahme jetzt aktivieren?',
        'button': 'Aktivieren',
    },
    'withdraw': {
        'feld': 'withdrawn',
        'wert': True,
        'titel': 'Stellungnahme zurückziehen',
        'frage': 'Möchten Sie diese Stellungnahme wirklich zurückziehen?',
        'button': 'Zurückziehen',
    },
    'reactivate': {
        'feld': 'withdrawn',
        'wert': False,
        'titel': 'Stellungnahme wieder aktivieren',
        'frage': 'Möchten Sie die zurückgezogene Stellungnahme wieder aktivieren?',
        'button': 'Wieder aktivieren',
    },
}


def _beitrag_aktion(request, aktion, **kwargs):
    """
    Gemeinsame Logik für Aktivieren / Zurückziehen / Reaktivieren einer Stellungnahme.

    GET  -> zeigt nur eine Bestätigungsseite an, es wird NICHTS geändert
            (GET muss "safe" sein: Prefetching, Link-Scanner und CSRF per <img>/Link
            dürfen keinen Zustand verändern).
    POST -> führt die Aktion aus (durch den CSRF-Schutz von Django abgesichert).

    Berechtigung: Admin einer Gebietskörperschaft des Plans, Superuser oder Gast-Nutzer
    mit der generic_id des Beitrags in der Session. Die Gebietskörperschaften werden
    aus dem Plan des Beitrags selbst abgeleitet und nicht aus der planid der URL.
    """
    cfg = _BEITRAG_AKTIONEN[aktion]
    plantyp = kwargs['plantyp']
    beitrag_model = _BEITRAG_MODELLE.get(plantyp)
    if beitrag_model is None:
        raise Http404("Unbekannter Plantyp")
    # Eigentlich sollte das ausgereicht habenm, weil die Berechtigungsprüfung im Anschluss erfolgt - mehr Filter sind aber sicherer als nur einer
    beitrag = get_object_or_404(beitrag_model, generic_id=kwargs['generic_id'])
    if plantyp == 'bplan':
        # beitrag = get_object_or_404(
        #    beitrag_model.objects.filter(bplan_beteiligung__pk=kwargs['beteiligungid'],
        #                                 bplan_beteiligung__bplan_id=kwargs['planid']),
        #    generic_id=kwargs['generic_id'])
        beteiligung = beitrag.bplan_beteiligung
        plan = beteiligung.bplan
    else:
        # beitrag = get_object_or_404(
        #    beitrag_model.objects.filter(fplan_beteiligung__pk=kwargs['beteiligungid'],
        #                                 fplan_beteiligung__bplan_id=kwargs['planid']),
        #    generic_id=kwargs['generic_id'])
        beteiligung = beitrag.fplan_beteiligung
        plan = beteiligung.fplan
    # Admins der Gebietskörperschaften oder Superuser
    access_allowed = _is_plan_admin(request, plan)
    # Gast-Nutzer: nur mit der uuid des Beitrags in der Session
    if not access_allowed and request.user.is_anonymous:
        if request.session.get('beitrag_generic_id') == str(beitrag.generic_id):
            access_allowed = True
    if not access_allowed:
        # Weiterleitung an das Authentifizierungsmodul - Gast-Nutzer muss sich durch die Angabe der richtigen EMail-Adresse authentifizieren
        return redirect("beteiligungbeitrag-authenticate", plantyp=plantyp, planid=kwargs['planid'], beteiligungid=kwargs['beteiligungid'], generic_id=kwargs['generic_id'])

    context = {
        'beitrag': beitrag,
        'plantyp': plantyp,
        'beteiligung': beteiligung,
        'plan': plan,
    }

    if request.method != "POST":
        # Nur Bestätigungsseite - keine Zustandsänderung
        context['action'] = cfg
        context['action_url'] = request.path
        return render(request, "xplanung_light/beitrag_action_confirm.html", context)

    if getattr(beitrag, cfg['feld']) != cfg['wert']:
        setattr(beitrag, cfg['feld'], cfg['wert'])
        beitrag.save()
    # Rückkehr zur Liste mit den Beiträgen (admins und superuser) oder auf die Detailseite des Beitrags
    if request.user.is_anonymous:
        # Wurde durch Redirect ersetzt, weil sonst bei F5 ein erneutes POST erfolgen würde
        return redirect("gastbeteiligungbeitrag-detail", plantyp=plantyp,
                        planid=kwargs['planid'], beteiligungid=kwargs['beteiligungid'],
                        generic_id=kwargs['generic_id'])
        # return render(request, "xplanung_light/gastbeteiligungbeitrag_detail.html", context)
    return redirect("beteiligungbeitrag-list", plantyp=plantyp, planid=kwargs['planid'], beteiligungid=kwargs['beteiligungid'])


@require_http_methods(["GET", "POST"])
def beitrag_activate(request, **kwargs):
    """
    Aktivieren eines Beitrags (Stellungnahme). GET zeigt die Bestätigungsseite, POST aktiviert.
    """
    return _beitrag_aktion(request, 'activate', **kwargs)


@require_http_methods(["GET", "POST"])
def beitrag_withdraw(request, **kwargs):
    """
    Zurückziehen eines Beitrags (Stellungnahme). GET zeigt die Bestätigungsseite, POST zieht zurück.
    """
    return _beitrag_aktion(request, 'withdraw', **kwargs)


@require_http_methods(["GET", "POST"])
def beitrag_reactivate(request, **kwargs):
    """
    Reaktivieren eines zurückgezogenen Beitrags (Stellungnahme). GET zeigt die Bestätigungsseite, POST reaktiviert.
    """
    return _beitrag_aktion(request, 'reactivate', **kwargs)


def beitrag_authenticate(request, **kwargs):
    """
    Funktion zur Authentifizierung eines Gast Nutzers. Die Authentifizierung erfolgt auf Basis der bei der Stellungnahme
    angegebenen EMail-Adresse. Die generic_id des Beitrags wird als Variable in die Session geschrieben und dient
    zur Prüfung der Berechtigung für das Aktivieren/Zurückziehen des Beitrags (Stellungnahme).

    :param request: Description
    :param kwargs: Description
    """
    # Switch für den Plantyp
    if kwargs['plantyp'] == 'bplan':
        beitrag_model = BPlanBeteiligungBeitrag
    if kwargs['plantyp'] == 'fplan':
        beitrag_model = FPlanBeteiligungBeitrag
    beitrag = get_object_or_404(beitrag_model, generic_id=kwargs['generic_id'])
    gast_beitrag_authenticate_form = GastBeitragAuthenticateForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST":
        if gast_beitrag_authenticate_form.is_valid():
            if beitrag.email == gast_beitrag_authenticate_form.cleaned_data['email']:
                # Speichern der uuid in die Session
                request.session['beitrag_generic_id'] = str(beitrag.generic_id)
                # Weiterleitung zur Detailseite der Stellungnahme
                return redirect("gastbeteiligungbeitrag-detail", plantyp=kwargs['plantyp'], planid=kwargs['planid'], beteiligungid=kwargs['beteiligungid'], generic_id=beitrag.generic_id)
            else:
                messages.error(
                    request, 'Die angegebene E-Mail wurde nicht für das Anlegen der Stellungnahme genutzt!')
                context = {}
                context['object'] = beitrag
                context['beitrag_generic_id'] = beitrag.generic_id
                context["form"] = gast_beitrag_authenticate_form
                # Erneute Aufforderung zur Authentifizierung - ggf. ändern, damit das nicht automatisch ausgefüllt werden kann.
                # Captcha bringt etwas Hilfe
                return render(request, "xplanung_light/gastbeteiligungbeitrag_authenticate.html", context)
    context = {}
    context['object'] = beitrag
    context['beitrag_generic_id'] = beitrag.generic_id
    context["form"] = gast_beitrag_authenticate_form
    return render(request, "xplanung_light/gastbeteiligungbeitrag_authenticate.html", context)


def beitrag_detail(request, **kwargs):
    """
    View für die Detailseite des Beitrags zum Beteiligungsverfahren. Der View dient in erster Linie für die Gast-Nutzer und
    wird im Gegensatz zum View für die admins per generic_id aufgerufen.

    :param request: Description
    :param kwargs: Description
    """
    # Switch für den Plantyp
    gemeinden = None
    if kwargs['plantyp'] == 'bplan':
        beitrag_model = BPlanBeteiligungBeitrag
        gemeinden = AdministrativeOrganization.objects.filter(
            bplan__id__in=[kwargs['planid']])
    if kwargs['plantyp'] == 'fplan':
        beitrag_model = FPlanBeteiligungBeitrag
        gemeinden = AdministrativeOrganization.objects.filter(
            fplan__id__in=[kwargs['planid']])
    # Wir brauchen auch das Datum des Beitrags - ziehen wir aus der History
    beitrag = beitrag_model.objects.annotate(
        last_changed=Subquery(
            beitrag_model.history.filter(id=OuterRef("pk")).order_by(
                '-history_date').values('history_date')[:1]
        )
    ).annotate(
        last_changed=Subquery(
            beitrag_model.history.filter(id=OuterRef("pk")).order_by(
                '-history_date').values('history_date')[:1]
        )
    ).filter(generic_id=kwargs['generic_id']).first()
    if beitrag is None:
        raise Http404("Beitrag nicht gefunden")
    # Permissions prüfen
    # Nur admins der Gebietskörperschaften oder superuser
    access_allowed = False
    if request.user.is_superuser == False:
        for gemeinde in gemeinden:
            for user in gemeinde.admin_orga_users.all():
                if user.user == request.user and user.is_admin:
                    # Zugriff wird erteilt - Nutzer ist Admin für eine der Gemeinden, für die der BPlan publiziert wird
                    access_allowed = True
    else:
        # Superuser dürfen immer freischalten
        access_allowed = True
    # Prüfung für den Fall des Gast-Nutzers - er darf die Funktion nur verwenden, wenn er die uuid in seiner Session hat
    if request.user.is_anonymous:
        if 'beitrag_generic_id' in request.session.keys():
            if request.session['beitrag_generic_id'] == str(kwargs['generic_id']):
                # print('beitrag id steht in session!')
                access_allowed = True
    if not access_allowed:
        # Weiterleitung an das Authentifizierungsmodul - Gast-Nutzer muss sich durch die Angabe der richtigen EMail-Adresse authentifizieren
        return redirect("beteiligungbeitrag-authenticate", plantyp=kwargs['plantyp'], planid=kwargs['planid'], beteiligungid=kwargs['beteiligungid'], generic_id=kwargs['generic_id'])
    context = {}
    context['beitrag'] = beitrag
    context['plantyp'] = kwargs['plantyp']
    if kwargs['plantyp'] == 'bplan':
        context['beteiligung'] = beitrag.bplan_beteiligung
        context['plan'] = beitrag.bplan_beteiligung.bplan
    if kwargs['plantyp'] == 'fplan':
        context['beteiligung'] = beitrag.fplan_beteiligung
        context['plan'] = beitrag.fplan_beteiligung.fplan
    return render(request, "xplanung_light/gastbeteiligungbeitrag_detail.html", context)


"""
Sicherheitspatch um Berechtigungsprüfung der folgenden Klassen auszulagern. Claude - 2026-11-04
"""


class RequestForRoleAdminMixin:
    """
    Berechtigungsprüfung für das Bearbeiten (Bestätigen/Zurückweisen) von Rollenanträgen.
    Muss in der Basisklassenliste NACH LoginRequiredMixin stehen, damit anonyme Nutzer
    zuerst zum Login geleitet werden.

    Erlaubt sind Superuser sowie Administratoren ALLER beantragten Organisationen,
    letztere nur für TÖB-Reporter-Anträge.
    """

    def dispatch(self, request, *args, **kwargs):
        self.role_request = get_object_or_404(RequestForRole, pk=kwargs['pk'])
        self.contact_org_admin = None
        if not request.user.is_superuser:
            if self.role_request.role != "TR":
                raise PermissionDenied(
                    "Nutzer kann nur TOEB-Reporter Rollen verwalten.")
            beantragt = set(
                self.role_request.organizations.values_list('pk', flat=True))
            administriert = set(
                AdminOrgaUser.objects.filter(
                    user=request.user, is_admin=True, organization_id__in=beantragt
                ).values_list('organization_id', flat=True))
            if not beantragt or beantragt != administriert:
                raise PermissionDenied(
                    "Nutzer ist nicht Administrator für alle beantragten Organisationen.")
            # Kontaktinformationen, damit der Antragsteller den Genehmiger erreichen kann
            self.contact_org_admin = request.user
        return super().dispatch(request, *args, **kwargs)


class RequestForRoleConfirm(LoginRequiredMixin, RequestForRoleAdminMixin, FormView):
    form_class = RequestForRoleConfirmForm
    template_name = "xplanung_light/requestforrole_form_confirm.html"
    success_url = reverse_lazy("requestforrole-admin-list")

    def get_context_data(self, **kwargs):
        # pk = self.kwargs['pk']
        context = super().get_context_data(**kwargs)
        context['anfrage'] = self.role_request
        # context['anfrage'] = RequestForRole.objects.get(id=pk)
        return context

    @transaction.atomic
    def form_valid(self, form):
        # Auslesen des pk zur Aktualisierung des Antragrecords
        # request = RequestForRole.objects.get(id=self.kwargs['pk'])
        request = self.role_request
        contact_org_admin = self.contact_org_admin
        organizations = []
        # Administratorrollen anlegen
        for organization in request.organizations.all():
            # print(organization)
            # Füge Rolle für Nutzer hinzu
            # get or create !
            try:
                obj = AdminOrgaUser.objects.get(
                    user=request.owned_by_user, organization=organization)
            except AdminOrgaUser.DoesNotExist:
                obj = AdminOrgaUser()
                obj.user = request.owned_by_user
                obj.organization = organization
            if request.role == "OA":
                obj.is_admin = True
            if request.role == "TR":
                obj.is_toeb_reporter = True
            obj.save()
            organizations.append(organization)
        request.editing_note = form.cleaned_data['editing_note']
        request.delete_reason = 'c'
        request.save()
        request.delete()
        messages.add_message(self.request, messages.SUCCESS,
                             "Antrag " + str(self.kwargs['pk']) + " wurde bestätigt!")
        # Senden einer EMail mit Benachrichtung an Antragsteller
        # Senden einer EMail mit Benachrichtung an Antragsteller
        subject = str("XPlanung-light: Ihr Antrag auf Zuweisung der " +
                      request.get_role_display() + "-Rolle vom " + datetime.date.today().strftime('%Y-%m-%d'))
        html_content = render_to_string("xplanung_light/email/role_antrag_confirm.html", context={
                                        "organizations": organizations, "metadata_contact": settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'], "contact_org_admin": contact_org_admin, },)
        text_content = render_to_string("xplanung_light/email/role_antrag_confirm.txt", context={
                                        "organizations": organizations, "metadata_contact": settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'], "contact_org_admin": contact_org_admin, },)
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['email'],
            to=[str(request.owned_by_user.email),],
            # bcc=[str(farmshop.contact_email),],
            reply_to=[
                settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['email'],]
        )
        # email.content_subtype = "text"
        email.attach_alternative(html_content, "text/html")
        email.send(fail_silently=True)
        # TODO
        return super().form_valid(form)


class RequestForRoleRefuse(LoginRequiredMixin, RequestForRoleAdminMixin, FormView):
    form_class = RequestForRoleRefuseForm
    template_name = "xplanung_light/requestforrole_form_refuse.html"
    success_url = reverse_lazy("requestforrole-admin-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['anfrage'] = self.role_request
        return context

    def form_valid(self, form):
        request = self.role_request
        contact_org_admin = self.contact_org_admin
        request.editing_note = form.cleaned_data['editing_note']
        request.delete_reason = 'r'
        request.save()
        request.delete()
        messages.add_message(self.request, messages.SUCCESS, "Antrag " +
                             str(self.kwargs['pk']) + " wurde zurückgewiesen!")
        # Senden einer EMail mit Benachrichtung an Antragsteller
        subject = str("XPlanung-light: Ihr Antrag auf Zuweisung der " +
                      request.get_role_display() + "-Rolle vom " + datetime.date.today().strftime('%Y-%m-%d'))
        html_content = render_to_string("xplanung_light/email/role_antrag_refuse.html", context={
                                        "editing_note": request.editing_note, "metadata_contact": settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'], "contact_org_admin": contact_org_admin, },)
        text_content = render_to_string("xplanung_light/email/role_antrag_refuse.txt", context={
                                        "editing_note": request.editing_note, "metadata_contact": settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'], "contact_org_admin": contact_org_admin, },)
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['email'],
            to=[str(request.owned_by_user.email),],
            # bcc=[str(farmshop.contact_email),],
            reply_to=[
                settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['email'],]
        )
        # email.content_subtype = "text"
        email.attach_alternative(html_content, "text/html")
        email.send(fail_silently=True)
        # TODO
        return super().form_valid(form)
