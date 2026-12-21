# -*- coding: utf-8 -*-
"""OWS-Proxy pro Plan: vollvektorielle Darstellung aus dem XPlanung-GML.

Zusaetzlich zum OWS pro Kommune (`/organization/<pk>/ows/`) erhalten Plaene
mit im Modell hinterlegtem XPlanung-GML (`xplan_gml`) einen eigenen Dienst
(`/bplan/<pk>/ows/`, `/fplan/<pk>/ows/`), der die Objektarten des GML mit den
mitgelieferten Zeichenvorschriften malt. Welches Regelwerk das ist, steht im
optionalen Pfadteil dahinter: `/bplan/3/ows/sld/` nimmt die SLD-Dateien des
Repos, `/bplan/3/ows/mapfile/` die CLASS-Dateien aus den SE-Vorlagen der
XPlanBox; angeboten wird, was
XPLANUNG_LIGHT_CONFIG['plan_ows_styles'] zulaesst (ohne Angabe der erste
Eintrag). Gezeichnet wird derselbe Stand, den die
Proxy-Route `/bplan/<pk>/xplan/` ausliefert — Verwalteraenderungen an
Planattributen wirken damit sofort, und die Berechtigung faellt mit der
Objektberechtigung des Plans zusammen. Plaene ohne (renderbares) GML antworten
mit 404 — der Dienst publiziert nur, was er wirklich zeichnen kann.
"""
import threading
from urllib.parse import parse_qs

from django.conf import settings
from django.core.cache import cache
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404
from django.urls import reverse

import mapscript

from django.apps import apps

from xplanung_light.helper.vollvektoriell import (
    gml_datei_fuer_plan, generate_mapfile_plan, plan_ows_stile,
    standard_stil, KARTE_PFADE)
from xplanung_light.models import BPlan, FPlan
from xplanung_light.views.views import verwerfe_ows_schreibparameter

# MapServer biegen prozessweit den stdout um (msIO_installStdoutToBuffer).
# Zwei gleichzeitige Kartenanfragen — der Dev-Server ist threaded, und
# ein Leaflet-Client schickt pro Ansicht sofort 18 Kacheln — wuerden sich
# gegenseitig die Bildbytes lesen. Produktion faehrt zwar sync-Worker ohne
# Threads (AGENTS.md 4a), aber die Sperre kostet nichts und macht den
# Dienst unter jeder Thread-Konfiguration korrekt.
_DISPATCH_SPERRE = threading.Lock()


def ows_plan(request, pk: int, plantyp: str, stil=None):
    """OWS-Proxy fuer die vollvektoriellen Ebenen eines einzelnen Plans.

    Anonym zugaenglich wie der Kommune-OWS, aber nur fuer oeffentliche
    Plaene mit XPlanung-GML im Modell; sonst 404. Auf Wirksamkeit wird
    nicht geprueft (Ausdruckliche Entscheidung vom 21.12.2026): Der Dienst
    soll Plaene auch vor dem Inkrafttretensdatum zeichnen koennen — die
    Uebersichts-WMS der Kommune (Falle 5.2: nur wirksame Plaene) bleiben
    davon unberuehrt. Der Link auf der Detailseite faellt mit derselben
    Regel in helper/vollvektoriell.py, damit beide nicht auseinanderlaufen.

    Der optionale Pfadteil nach /ows/ waehlt die Zeichenvorschrift
    (`/bplan/3/ows/mapfile/`): angeboten werden die Stile aus
    XPLANUNG_LIGHT_CONFIG['plan_ows_styles'], die helper/vollvektoriell.py
    umsetzt — ohne Angabe der erste davon. Ein nicht angebotener Stil
    antwortet mit 404, wie ein Plan ohne GML: der Dienst publiziert nur,
    was er wirklich zeichnen kann.
    """
    if plantyp not in ('bplan', 'fplan'):
        raise Http404("Unbekannter Plantyp")
    angebote = plan_ows_stile()
    if stil is None:
        if not angebote:
            raise Http404("Kein Stil eingerichtet")
    elif stil not in angebote:
        raise Http404("Stil nicht verfuegbar: %s" % stil)
    plan = get_object_or_404(BPlan if plantyp == 'bplan' else FPlan,
                             pk=pk, public=True)
    datei = gml_datei_fuer_plan(plan)
    if datei is None:
        raise Http404("Kein XPlanung-GML vorhanden")
    _, stempel = datei
    stil = stil or angebote[0]

    # Der Stil gehoert in die Onlineresource: ein Client, der die Adresse aus
    # GetCapabilities uebernimmt, soll denselben Stil zurueckbekommen.
    ows_uri = request.build_absolute_uri(reverse(
        '%s-ows-stil' % plantyp, kwargs={"pk": pk, "stil": stil}))
    # Cache-Key fuehrt den Content-Stempel des GML und den Stil mit: eine
    # Attributaenderung des Verwaltets (oder ein anderer Stil) aendert den
    # Schluessel, die 20-Sekunden-Frist bleibt wie bei den uebrigen Mapfiles.
    schluessel = "mapfile_plan_%s_%s_%s_%s" % (plantyp, pk, stil, stempel)
    mapfile = cache.get(schluessel)
    if mapfile is None:
        mapfile = generate_mapfile_plan(plan, ows_uri, stil)
        if mapfile is None:
            raise Http404("GML enthaelt keine renderbaren Objektarten")
        cache.set(schluessel, mapfile,
                  settings.XPLANUNG_LIGHT_CONFIG['mapfile_cache_duration_seconds'])
    elif settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
        mapfile = mapfile.replace('http://', 'https://')

    req = mapscript.OWSRequest()
    qs = parse_qs(request.META['QUERY_STRING'])
    # SLD/SLD_BODY bleiben draussen (SSRF-Schutz wie im Kommune-OWS)
    verwerfe_ows_schreibparameter(qs)
    for k, v in qs.items():
        req.setParameter(k, ','.join(v))

    # Die Sperre umfasst die gesamte mapscript-Arbeit: msLoadMapFromString
    # oeffnet die OGR-Verbindung zum GML schon beim Laden, und der
    # OGR-Verbindungspool (CLOSE_CONNECTION=DEFER) ist gegen gleichzeitigen
    # Zugriff aus mehreren Threads nicht geschuetzt — gemessen: ein
    # paralleles GetMap waehrend des Ladens endete mit SIGSEGV.
    with _DISPATCH_SPERRE:
        config = apps.get_app_config('xplanung_light')
        # mappath ist das SLD-Verzeichnis: ExternalGraphic referenzieren
        # "symbols/..." relativ (siehe helper KARTE_PFADE)
        if config.mapserver_config:
            map_obj = mapscript.msLoadMapFromString(
                mapfile, KARTE_PFADE, config.mapserver_config)
        else:
            map_obj = mapscript.msLoadMapFromString(
                mapfile, KARTE_PFADE, None)
        mapscript.msIO_installStdoutToBuffer()
        try:
            try:
                dispatch_status = map_obj.OWSDispatch(req)
            finally:
                # Immer entladen: wirft OWSDispatch — MapServer 8.4 lehnt z. B.
                # GetMap ohne STYLES ab — bliebe die prozessweite stdout-Umleitung
                # sonst stehen und der Worker haengt (gemessen auf dem Dev-Server).
                content_type = mapscript.msIO_stripStdoutBufferContentType()
                mapscript.msIO_stripStdoutBufferContentHeaders()
                result = bytes(mapscript.msIO_getStdoutBufferBytes())
        except mapscript.MapServerError as fehler:
            # Fachliche Ablehnung durch MapServer (z. B. unbekannte Layer): 400
            # mit der MapServer-Meldung statt 500 — der Dienst bleibt benutzbar.
            return HttpResponseBadRequest("MapServer-Fehler: %s" % fehler)
    if dispatch_status != mapscript.MS_SUCCESS:
        if dispatch_status == mapscript.MS_DONE:
            return HttpResponse("No valid OWS Request!")
        if dispatch_status == mapscript.MS_FAILURE:
            return HttpResponse("No valid OWS Request not successfully processed!")
    http_response = HttpResponse(result)
    http_response['Content-Type'] = content_type
    http_response['Content-Length'] = str(len(result))
    return http_response
