from __future__ import annotations
import csv
import copy
from reportlab.platypus import Flowable
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.platypus import Frame, PageTemplate, NextPageTemplate, Paragraph, Table, TableStyle
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    SimpleDocTemplate, BaseDocTemplate, Paragraph, Spacer, HRFlowable,
    ListFlowable, ListItem, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict
import uuid
from django.views.generic import DetailView
from io import BytesIO
from django.contrib.auth.decorators import login_required
from django.shortcuts import HttpResponse
from xplanung_light.models import BPlanBeteiligung, FPlanBeteiligung, BPlanBeteiligungBeitrag, FPlanBeteiligungBeitrag, BPlan, FPlan
from django.http import FileResponse
from django.http import HttpResponse
from django.http import HttpResponseRedirect
from xplanung_light.models import BPlanBeteiligung, FPlanBeteiligung, AdministrativeOrganization, ToebUnit, AdminOrgaUser
from xplanung_light.models import BPlanBeitragStellungnahme, FPlanBeitragStellungnahme
from xplanung_light.tables import BeteiligungenTable, ToebUnitBeteiligungenTable, BeteiligungenOrgaTable
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.utils import timezone
from django.db.models import Count, F, Q, Value, OuterRef, Subquery, Exists
from django.db.models.functions import Concat
from django_tables2 import SingleTableView
from django_tables2.paginators import LazyPaginator
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import serializers
from django.db.models import JSONField, CharField, Func, Aggregate
from datetime import datetime
from django.urls import reverse
import json
from django.contrib.gis.geos import GEOSGeometry
import os
from django.core.exceptions import PermissionDenied
from django.conf import settings
from django.template.defaultfilters import filesizeformat
from xplanung_light.views.user import ExtentUserOrgaInfo
from xplanung_light.helper.pdf_bericht import bericht_link, bericht_text
from django.utils import timezone
from django.db.models import Avg, F, Q
from django.db.models import Case, When, Value, CharField
from django.db.models import Count, Q, ExpressionWrapper, BooleanField
from django.db.models.functions import (ExtractDay)
from django.shortcuts import get_object_or_404
# from django.db.models.aggregates import Aggregate

# Abstraktion für PostgreSQL und Spatialite: unten wählen
# organization_json_aggregation() und beitrag_json_aggregation() je nach
# connection.vendor. Auf Spatialite steht JSON_GROUP_ARRAY zur Verfügung, auf
# PostgreSQL das eingebaute JSONBAgg - beide Zweige laufen jetzt gegen eine
# echte Bank (tests/test_views_beteiligung.py, AggregatAufAktiverBankTests).
# Ein früherer Stand hatte stattdessen eine einzige JSON_GROUP_ARRAY-Klasse für
# beide Banken; die ist entfernt, weil sie auf PostgreSQL kein SQL liefert und
# im Code nirgends aufgerufen wurde.
from django.contrib.postgres.aggregates import JSONBAgg
from django.db.models.functions import JSONObject
from django.db import connection


class SQLiteJSONGroupArray(Aggregate):
    function = "JSON_GROUP_ARRAY"
    output_field = JSONField()
    template = '%(function)s(%(distinct)s%(expressions)s)'

    def __init__(self, *expressions, distinct=False, **extra):
        super().__init__(*expressions, **extra)
        self.distinct = 'DISTINCT ' if distinct else ''

    def as_sql(self, compiler, connection, **extra_context):
        extra_context['distinct'] = self.distinct
        return super().as_sql(compiler, connection, **extra_context)


class SQLiteJSONObject(Func):
    function = "json_object"


def sqlite_organization_aggregation(plantyp='bplan', beteiligung=False):

    if beteiligung:
        # print("aggregiere gemeinde")
        return SQLiteJSONGroupArray(
            SQLiteJSONObject(
                Value("id"), plantyp + "beteiligung__" +
                plantyp + "__gemeinde__id",
                Value("name"), plantyp + "beteiligung__" +
                plantyp + "__gemeinde__name",
            ),
            # Filter klappt nur, wenn überhaupt ein Beitrag abgegeben wurde, sonst nicht!
            # filter = Q(**{f"{plantyp}beteiligung__comments__toeb": F('toebunit__id')}),
            distinct=True,
        )
    else:
        return SQLiteJSONGroupArray(
            SQLiteJSONObject(
                Value("id"), plantyp + "__gemeinde__id",
                Value("name"), plantyp + "__gemeinde__name",
            ),
            distinct=True,
            # filter=Q(comments__toeb=F("toebunit__id"))
        )


def postgres_organization_aggregation(plantyp='bplan', beteiligung=False):

    if beteiligung:
        return JSONBAgg(
            JSONObject(
                id=plantyp + "beteiligung__" + plantyp + "__gemeinde__id",
                name=plantyp + "beteiligung__" + plantyp + "__gemeinde__name",
            ),
            distinct=True,
            # filter=Q(bplanbeteiligung__comments__toeb=F("toebunit__id"))
        )
    else:
        return JSONBAgg(
            JSONObject(
                id=plantyp + "__gemeinde__id",
                name=plantyp + "__gemeinde__name",
            ),
            distinct=True,
            # filter=Q(comments__toeb=F("toebunit__id"))
        )


def organization_json_aggregation(plantyp='bplan', beteiligung=False):
    if connection.vendor == "postgresql":
        return postgres_organization_aggregation(plantyp, beteiligung)

    if connection.vendor == "sqlite":
        result = sqlite_organization_aggregation(plantyp, beteiligung)
        return result

    raise NotImplementedError


"""
Die folgenden Funktionen werden benötigt, um Aggregate mit definierten Filtern umzusetzen.
Die Beiträge eines Reporters können ja pro ToebUnit abgegeben werden. Daher aggregrieren wir hier 
pro ToebUnit in ein jsonArray
"""


def sqlite_beitrag_aggregation(plantyp='bplan'):

    if plantyp == 'bplan':
        return SQLiteJSONGroupArray(
            SQLiteJSONObject(
                Value("id"), plantyp + "beteiligung__comments__id",
            ),
            filter=Q(bplanbeteiligung__comments__toeb=F("toebunit__id")),
            distinct=True,
        )
    if plantyp == 'fplan':
        return SQLiteJSONGroupArray(
            SQLiteJSONObject(
                Value("id"), plantyp + "beteiligung__comments__id",
            ),
            filter=Q(fplanbeteiligung__comments__toeb=F("toebunit__id")),
            distinct=True,
        )


def postgres_beitrag_aggregation(plantyp='bplan'):
    if plantyp == 'bplan':
        return JSONBAgg(
            JSONObject(
                id=plantyp + "beteiligung__comments__id",
                # name = plantyp + "beteiligung__" + plantyp + "__gemeinde__name",
            ),
            filter=Q(bplanbeteiligung__comments__toeb=F("toebunit__id")),
            distinct=True,
        )
    if plantyp == 'fplan':
        return JSONBAgg(
            JSONObject(
                id=plantyp + "beteiligung__comments__id",
                # name = plantyp + "beteiligung__" + plantyp + "__gemeinde__name",
            ),
            filter=Q(fplanbeteiligung__comments__toeb=F("toebunit__id")),
            distinct=True,
        )


def beitrag_json_aggregation(plantyp='bplan'):

    if connection.vendor == "postgresql":
        return postgres_beitrag_aggregation(plantyp)

    if connection.vendor == "sqlite":
        result = sqlite_beitrag_aggregation(plantyp)
        return result

    raise NotImplementedError


class TrefferzahlMixIn:
    """
    Hilfstklasse für die Beteiligungslisten: Trefferzahl und Seite getrennt ermitteln.

    Warum das noetig ist: die Listen vereinigen zwei annotierte Abfragen und zaehlen
    dabei Beitraege, Anlagen und Gemeinden mit hoch. django-tables2 paginiert
    standardmaessig nummeriert und loest dafuer ein count() ueber genau diesem Queryset
    aus — dieselbe teure Berechnung, die die Seite selbst schon kostet. In den Vorlagen
    stand zusaetzlich ``{{ object_list.count }}``, damit lief die Rechnung pro
    Seitenaufruf dreimal. Auf einem Bestand mit 20.000 Plaenen und 500.000
    TÖB-Zuweisungen waren das 8,5 Sekunden fuer eine Seite mit 25 Zeilen.

    Diese Klasse
      1. stellt die Seiteneinteilung auf ``LazyPaginator`` um — die Gesamtzahl wird
         nicht vorab ermittelt, der Blätterblock zeigt deshalb die Seiten bis eine über
         die aktuelle und erst am Ende die korrekte Gesamtzahl,
      2. liefert ``context['anzahl']`` aus den kahlen Filter-Querysets, die die View in
         ``self.zaehler_basis`` hinterlegt, die Zahl der Plaene dahinter aus
         ``self.zaehler_basis_plaene`` (``context['anzahl_plaene']``), und
      3. erspart damit auch der "Anzahl"-Zeile der Vorlage die teure Abfrage.

    Die Trefferzahl darf aus den Querysets vor den Annotationen kommen: die Aggregate
    rechnen je Verfahren hoch, sie veraendern die Zahl der Zeilen nicht, und die
    Vereinigung beider Haelften ist duplikatfrei (siehe die Kommentare in get_queryset).
    """

    # verhindert das count() der nummerierten Seiteneinteilung, siehe Docstring
    table_pagination = {"paginator_class": LazyPaginator}

    # wird von get_queryset gefuellt; leer, wenn eine View den Mixin ohne Zähler nutzt
    zaehler_basis = ()

    # dieselben Filter, aber auf die Plaene eingeschraenkt — liefert die zweite Zahl
    # (Schluessel ``anzahl_plaene``); leer, wenn eine View sie nicht anbietet
    zaehler_basis_plaene = ()

    def get_context_data(self, **kwargs):
        """
        Kontext um die Trefferzahl der Liste (Schluessel ``anzahl``) und um die Zahl
        der Plaene hinter diesen Verfahren (Schluessel ``anzahl_plaene``) ergaenzen.

        Zwei Zahlen, weil die Liste und die Karte verschiedene Einheiten zaehlen: die
        Liste beginnt bei den Verfahren, ein Plan mit zwei laufenden Verfahren sind
        zwei Zeilen. Die Ebenen der Karte (views.ows_beteiligungen) vereinigen
        dieselben Verfahren auf die Geometrie des Plans — daraus wird ein Punkt. Ohne
        die zweite Zahl hielt man die Differenz der beiden Seiten fuer einen Fehler.
        """
        context = super().get_context_data(**kwargs)
        if self.zaehler_basis:
            context['anzahl'] = sum(basis.count()
                                    for basis in self.zaehler_basis)
        else:
            # Ausweichfall: ueber den Listenqueryset zahlen, damit die Vorlage nie ohne
            # Zahl dasteht. Langsam, aber richtig — sieht man einer View an.
            context['anzahl'] = context['object_list'].count()
        if self.zaehler_basis_plaene:
            # Die Summe der beiden Haelften ist richtig: BPlan und FPlan sind eigene
            # Tabellen, ihr Nummernkreis wiederholt sich — dieselbe Zahl in beiden
            # Haelften sind zwei verschiedene Plaene.
            context['anzahl_plaene'] = sum(basis.count()
                                           for basis in self.zaehler_basis_plaene)
        else:
            # keine Zahl, keine Aussage: die Vorlage laesst den Zusatz dann weg
            context['anzahl_plaene'] = None
        return context


class BeteiligungenListView(TrefferzahlMixIn, ExtentUserOrgaInfo, SingleTableView):
    """
    Klasse zur Anzeige der laufenden BPlan- und FPlan-Verfahren aller Gebietskörperschaften.
    View ist nicht beschränkt und soll vom Bürger angesehen werden. In Dashboard verlinkt.
    Der View soll auch für angemeldete Nutzer funktionieren - dann aber gefiltert auf die eigenen Verfahren.

    """
    template_name = "xplanung_light/beteiligungen.html"
    table_class = BeteiligungenTable

    def get_queryset(self):
        """
        Überschreiben von get_queryset um ein union verschiedener Modelle zu ermöglichen.

        Die Trefferzahl für die Vorlage liegt in self.zaehler_basis und wird von
        TrefferzahlMixIn gezählt: ein count() über dem vereinigten, annotierten Queryset
        wäre dieselbe teure Abfrage wie die Seite selbst.

        :param self: Description
        """
        # Der Stichtag des Verfahrensfensters ist ein Datum, kein Zeitstempel: die
        # Felder bekanntmachung_datum und end_datum sind DateFields. Mit
        # timezone.now() verglich die Bank Mitternacht mit dem laufenden Zeitpunkt,
        # und ein Verfahren, das heute endet, fiel heraus. Ausserdem nimmt Django den
        # Zeitanteil eines DateTime-Werts in einer DateField-Bedingung ab, ohne ihn
        # in die Ortszeit zu drehen — gerechnet wurde also nach UTC. Dieselben
        # Bedingungen stehen als SQL in views.ows_beteiligungen (Karte); beide
        # rechnen jetzt mit demselben Stichtag.
        stichtag = timezone.localdate()
        beteiligungen_bplaene = BPlanBeteiligung.objects.filter(
            end_datum__gte=stichtag
        ).filter(
            bekanntmachung_datum__lte=stichtag, bplan__public=True
        )
        beteiligungen_fplaene = FPlanBeteiligung.objects.filter(
            end_datum__gte=stichtag
        ).filter(
            bekanntmachung_datum__lte=stichtag, fplan__public=True
        )
        # Filter für Administratoren
        if not self.request.user.is_superuser and not self.request.user.is_anonymous:
            beteiligungen_bplaene = beteiligungen_bplaene.filter(
                bplan__gemeinde__admin_orga_users__user=self.request.user, bplan__gemeinde__admin_orga_users__is_admin=True)
            beteiligungen_fplaene = beteiligungen_fplaene.filter(
                fplan__gemeinde__admin_orga_users__user=self.request.user, fplan__gemeinde__admin_orga_users__is_admin=True)
        # Zahl der Verfahren: dieselben Filter, aber ohne die Annotationen. Das distinct()
        # ist hier noetig, weil ein Plan mehreren Gemeinden zugeordnet sein kann
        # (ManyToManyField) und der Admin-Filter ueber die Gemeinden dasselbe Verfahren
        # sonst mehrfach zaehlen wuerde.
        self.zaehler_basis = (
            beteiligungen_bplaene.values('id').distinct(),
            beteiligungen_fplaene.values('id').distinct(),
        )
        # Zahl der Plaene hinter diesen Verfahren — die zweite Zahl der Vorlage. Die
        # Ebene der Karte zeichnet Plaene, keine Verfahren: zwei laufende Verfahren
        # desselben Plans sind zwei Zeilen dieser Liste, aber ein Punkt auf der Karte.
        self.zaehler_basis_plaene = (
            beteiligungen_bplaene.values('bplan').distinct(),
            beteiligungen_fplaene.values('fplan').distinct(),
        )
        # Grundlage fuer die Klickflaechen der Kartenansicht (siehe _karte_klickflaechen):
        # dieselben Querysets wie unten, nur noch ohne die Annotationen
        self._karten_basis = (beteiligungen_bplaene, beteiligungen_fplaene)
        beteiligungen_bplaene = beteiligungen_bplaene.distinct().annotate(
            xplan_name=F('bplan__name'), plantyp=Value('BPlan'), xplan_id=F('bplan__id'), gemeinden=organization_json_aggregation()
        )
        beteiligungen_fplaene = beteiligungen_fplaene.distinct().annotate(
            xplan_name=F('fplan__name'), plantyp=Value('FPlan'), xplan_id=F('fplan__id'), gemeinden=organization_json_aggregation(plantyp='fplan')
        )
        # Info:
        # union(), intersection(), and difference() return model instances of the type of the first QuerySet even if the arguments are QuerySets of other models. Passing different models works as long as the SELECT list is the same in all QuerySets (at least the types, the names don’t matter as long as the types in the same order).
        # https://pythonguides.com/union-operation-on-models-django/
        # all=True: die beiden Hälften sind durch plantyp zu unterscheiden, ein DISTINCT
        # über beide wäre reine Mehrarbeit — jede Hälfte ist ohnehin schon distinct.
        beteiligungen_plaene = beteiligungen_bplaene.union(
            beteiligungen_fplaene, all=True).order_by('end_datum')
        return beteiligungen_plaene

    def get_context_data(self, **kwargs):
        """Kontext um die Grundlagen der Kartenansicht ergaenzen.

        Die Schluessel der Ebenen entsprechen denen der Planlisten
        (views/xplan.py), damit die Vorlage dasselbe Muster fuer Grund- und
        Overlay-Ebenen verwenden kann. ``markers`` enthaelt die
        Geltungsbereiche der Treffer als GeoJSON; die Vorlage legt sie als
        unsichtbare Klickflaechen ueber die MapServer-Karte, damit ein Klick
        auf ein Verfahren dessen Offentliche Seite in einem neuen Fenster oeffnet.
        """
        context = super().get_context_data(**kwargs)
        if 'further_base_layers' in settings.XPLANUNG_LIGHT_CONFIG:
            context['further_base_layers'] = settings.XPLANUNG_LIGHT_CONFIG['further_base_layers']
        if 'overlay_layers' in settings.XPLANUNG_LIGHT_CONFIG:
            context['overlay_layers'] = settings.XPLANUNG_LIGHT_CONFIG['overlay_layers']
        context['markers'] = self._karte_klickflaechen()
        return context

    def _karte_klickflaechen(self):
        """Geltungsbereiche aller Treffer als GeoJSON-FeatureCollection.

        Aufbau wie in den Planlisten (views/xplan.py): eine FeatureCollection
        mit vereinfachten Geometrien (simplify beschleunigt den View
        erheblich). Die sichtbare Darstellung uebernimmt der WMS des
        MapServers (mit seinen Symbolen); diese Flaechen liegen darueber und
        dienen nur dem Klick. Pro Verfahren wird eine Zeile gezahlt, weil
        dasselbe Verfahren mehreren Gemeinden zugeordnet sein kann
        (ManyToManyField).
        """
        grundlage = getattr(self, '_karten_basis', None)
        featurecollection = {}
        featurecollection['type'] = "FeatureCollection"
        featurecollection['crs'] = {}
        featurecollection['crs']['type'] = "name"
        featurecollection['crs']['properties'] = {}
        featurecollection['crs']['properties']['name'] = "EPSG:4326"
        featurecollection['features'] = []
        if not grundlage:
            return featurecollection
        for abfrage, id_feld, name_feld, plantyp in (
                (grundlage[0], 'bplan__id', 'bplan__name', 'bplan'),
                (grundlage[1], 'fplan__id', 'fplan__name', 'fplan')):
            for treffer in abfrage.values(
                    plan_id=F(id_feld), name=F(name_feld),
                    geometrie=F(plantyp + '__geltungsbereich')).distinct():
                if treffer['geometrie'] is None:
                    continue
                feature = {}
                feature['type'] = "Feature"
                feature['id'] = treffer['plan_id']
                feature['properties'] = {}
                feature['properties']['id'] = treffer['plan_id']
                feature['properties']['pk'] = treffer['plan_id']
                feature['properties']['name'] = treffer['name']
                feature['properties']['plantyp'] = plantyp
                # Alternativ - geometry ueber geos vereinfachen ;-)
                geosgeometry = GEOSGeometry(treffer['geometrie'])
                # Zaehle die Stuetzpunkte der generalisierten Geometrie, wenn unter 5,
                # dann sollte die Geometrie so ausgeliefert werden, wie sie ist
                if geosgeometry.simplify(0.0005).num_coords >= 5:
                    feature['geometry'] = json.loads(
                        geosgeometry.simplify(0.0005).json)
                else:
                    feature['geometry'] = json.loads(geosgeometry.json)
                featurecollection['features'].append(feature)
        return featurecollection


class BeteiligungenOrgaListView(LoginRequiredMixin, BeteiligungenListView):
    """
    Klasse für die Darstellung einer Liste aller Beteiligungsverfahren einer Gebietskörperschaft. Der View ist in 
    in der den Orga-Admins zugänglichen Übersichtsseite verlinkt. Ein nicht angemeldeter Nutzer wird zum login 
    weitergeleitet.

    """
    template_name = "xplanung_light/organization_beteiligungen.html"
    table_class = BeteiligungenOrgaTable
    # Dynamic Forms with HTMX
    # https://www.youtube.com/watch?v=XdZoYmLkQ4w

    # dispatch - check user is admin for organization or superuser
    def dispatch(self, request, *args, **kwargs):
        if not self.request.user.is_authenticated:
            # Fall wird vom LoginRequiredMixin gesteuert
            return super().dispatch(request, *args, **kwargs)
        if self.request.user.is_superuser:
            # superuser darf alles
            return super().dispatch(request, *args, **kwargs)
        # Prüfung auf Admin-Rolle des angemeldeten Nutzers zur angefragten Organisation
        is_admin = AdministrativeOrganization.objects.filter(pk=kwargs['pk']).filter(
            admin_orga_users__user=self.request.user,
            admin_orga_users__is_admin=True,
        ).exists()
        if not is_admin:
            # 403
            raise PermissionDenied(
                "Nutzer hat keine Berechtigungen auf die angefragten Objekte!"
            )
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        # if 'pk' in self.kwargs.keys():
        #    print("Got pk: " + str(self.kwargs['pk']))
        # self.publisher = get_object_or_404(Publisher, name=self.kwargs["publisher"])
        # 403 wenn user nicht admin ist!
        # derselbe Stichtag wie in BeteiligungenListView und in der Karte
        stichtag = timezone.localdate()
        beteiligungen_bplaene = BPlanBeteiligung.objects.filter(
            bplan__gemeinde__id=self.kwargs['pk']
        ).filter(
            end_datum__gte=stichtag,
            bekanntmachung_datum__lte=stichtag
        )
        beteiligungen_fplaene = FPlanBeteiligung.objects.filter(
            fplan__gemeinde__id=self.kwargs['pk']
        ).filter(
            end_datum__gte=stichtag,
            bekanntmachung_datum__lte=stichtag
        )
        if not self.request.user.is_superuser and not self.request.user.is_anonymous:
            beteiligungen_bplaene = beteiligungen_bplaene.filter(
                bplan__gemeinde__admin_orga_users__user=self.request.user, bplan__gemeinde__admin_orga_users__is_admin=True
            )
            beteiligungen_fplaene = beteiligungen_fplaene.filter(
                fplan__gemeinde__admin_orga_users__user=self.request.user, fplan__gemeinde__admin_orga_users__is_admin=True
            )
        # Zahl der Verfahren ohne die Annotationen; distinct, weil ein Plan mehreren
        # Gemeinden zugeordnet sein kann und die Filter ueber die Gemeinden (zwei
        # ManyToMany-Sprünge) dasselbe Verfahren mehrfach zaehlen.
        self.zaehler_basis = (
            beteiligungen_bplaene.values('id').distinct(),
            beteiligungen_fplaene.values('id').distinct(),
        )
        # dazu die Zahl der Plaene hinter den Verfahren (siehe BeteiligungenListView)
        self.zaehler_basis_plaene = (
            beteiligungen_bplaene.values('bplan').distinct(),
            beteiligungen_fplaene.values('fplan').distinct(),
        )
        # Das distinct() uebernimmt die Aufgabe, die bisher die Vereinigung geleistet
        # hat: dieselbe Zeile mehrmals aus den Gemeinde-Sprüngen herauskommt.
        beteiligungen_bplaene = beteiligungen_bplaene.annotate(
            xplan_name=F('bplan__name'),
            xplan_id=F('bplan__id'),
            plantyp=Value('BPlan')
        ).distinct()
        # ).annotate(
        #    count_comments=Count('comments', distinct=True)
        # )
        beteiligungen_fplaene = beteiligungen_fplaene.annotate(
            xplan_name=F('fplan__name'),
            xplan_id=F('fplan__id'),
            plantyp=Value('FPlan')
        ).distinct()
        # ).annotate(
        #    count_comments=Count('comments', distinct=True)
        # )
        # https://pythonguides.com/union-operation-on-models-django/
        # all=True: die beiden Hälften sind durch plantyp zu unterscheiden, ein DISTINCT
        # über beide wäre reine Mehrarbeit — jede Hälfte ist ohnehin schon distinct.
        beteiligungen_plaene = beteiligungen_bplaene.union(
            beteiligungen_fplaene, all=True).order_by('end_datum')
        return beteiligungen_plaene

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['gemeinde'] = get_object_or_404(AdministrativeOrganization, 
            pk=self.kwargs['pk'])
        return context


class ToebUnitBeteiligungenListView(TrefferzahlMixIn, ExtentUserOrgaInfo, LoginRequiredMixin, SingleTableView):
    """
    Klasse für die Anzeige der Liste der Beteiligungsverfahren für eine TOEB-Unit. Diese bekommt nur die Beteiligungsverfahren zu sehen,
    denen sie zugewiesen wurde. Daher der Filter nach Typ und TOEB-Unit editors.
    """
    template_name = "xplanung_light/beteiligungen.html"
    table_class = ToebUnitBeteiligungenTable

    def get_queryset(self):
        """
        Überschreiben von get_queryset um ein union verschiedener Modelle zu ermöglichen.

        Drei Punkte an der Abfrageform, die zusammen einige Sekunden auf Hundertstel
        bringen (gemessen auf PostGIS mit 20.000 Plänen und 500.000 TÖB-Zuweisungen):

        1. Die TÖB-Units des Nutzers stehen als ausgerechnete Zahlliste in der
           Einschränkung, nicht als Unterrabfrage. Als Unterrabfrage wird die Bedingung
           erst nach dem Voraggregieren geprüft — die Zuweisungstabelle läuft dann
           voll durch, obwohl ein Reporter nur einen Bruchteil ihrer Zeilen sieht.
        2. union(all=True): die beiden Hälften sind durch plantyp zu unterscheiden, ein
           DISTINCT über beide ist reine Mehrarbeit — über Zeilen mit JSON-Spalten.
        3. Kein distinct() in den Hälften: die Aggregate gruppieren über die Kennung der
           Zuweisung, jede Ausgabezeile ist damit schon eindeutig.

        Die Zahl der Treffer kommt aus self.zaehler_basis, also aus den Querysets vor
        den Annotationen; gezählt wird sie von TrefferzahlMixIn.

        :param self: Description
        """
        # Check ob der angemeldete user irgendeine Orga hat, für die is_admin = True ist
        # if self.request.user.is_authenticated:
        #    if not AdminOrgaUser.objects.filter(user=self.request.user, is_admin=True).exists():
        #        raise PermissionDenied('Nutzer hat keine Admin-Rolle!')
        # Subquery, ob ein passender Kommentar existiert
        kommentar_existiert = BPlanBeteiligungBeitrag.objects.filter(
            bplan_beteiligung__id=OuterRef('bplanbeteiligung__id'),
            toeb=OuterRef('toebunit__id')
        )
        # derselbe Stichtag wie in BeteiligungenListView und in der Karte
        stichtag = timezone.localdate()
        beteiligungen_bplaene = BPlanBeteiligung.assigned_toebs.through.objects.filter(
            bplanbeteiligung__end_datum__gte=stichtag
        ).filter(
            bplanbeteiligung__bekanntmachung_datum__lte=stichtag, bplanbeteiligung__bplan__public=True, bplanbeteiligung__typ__in=['2000', '20001']
        )
        beteiligungen_fplaene = FPlanBeteiligung.assigned_toebs.through.objects.filter(
            fplanbeteiligung__end_datum__gte=stichtag
        ).filter(
            fplanbeteiligung__bekanntmachung_datum__lte=stichtag, fplanbeteiligung__fplan__public=True, fplanbeteiligung__typ__in=['2000', '20001']
        )
        # if self.request.user.is_anonymous:
        #    raise PermissionDenied("Keine Berechtigung!")
        # Die TÖB-Units, deren Verfahren der Nutzer sieht — als Liste von Kennungen,
        # damit die Einschränkung vor dem Aggregieren greift (siehe Docstring). Eine
        # leere Liste schliesst alle Verfahren aus: wer keiner Einheit zugeteilt ist,
        # sieht nichts.
        if not self.request.user.is_superuser:
            toeb_ids = list(ToebUnit.objects.filter(
                editors__user=self.request.user, editors__is_toeb_reporter=True
            ).values_list('id', flat=True))
            beteiligungen_bplaene = beteiligungen_bplaene.filter(
                toebunit__in=toeb_ids)
            beteiligungen_fplaene = beteiligungen_fplaene.filter(
                toebunit__in=toeb_ids)

        # Zahl der Verfahren: die Querysets vor den Annotationen. Die Aggregate rechnen
        # je Verfahren hoch, sie veraendern die Zahl der Zeilen nicht — gruppiert wird
        # ueber die Kennung der Zuweisung — und die Vereinigung ist duplikatfrei.
        self.zaehler_basis = (beteiligungen_bplaene, beteiligungen_fplaene)
        # Zahl der Plaene hinter diesen Zuweisungen — dieselben Filter, nur auf den
        # Plan eingeschraenkt. Ein Verfahren, das zwei Einheiten derselben Reporterin
        # zugewiesen ist, zaehlt in der Liste einmal je Zuweisung; der Plan dahinter
        # soll nur ein Mal zaehlen (die Karte zeichnet ihn auch nur ein Mal).
        self.zaehler_basis_plaene = (
            beteiligungen_bplaene.values('bplanbeteiligung__bplan').distinct(),
            beteiligungen_fplaene.values('fplanbeteiligung__fplan').distinct(),
        )

        beteiligungen_bplaene = beteiligungen_bplaene.annotate(
            xplan_name=F('bplanbeteiligung__bplan__name'),
            plantyp=Value('BPlan'),
            beteiligung_typ=F('bplanbeteiligung__typ'),
            beteiligung_id=F('bplanbeteiligung__id'),
            xplan_id=F('bplanbeteiligung__bplan__id'),
            toeb_unit_name=F('toebunit__name'),
            toeb_unit_orga_name=F('toebunit__organization__name'),
            toeb_unit_id=F('toebunit__id'),
            end_datum=F('bplanbeteiligung__end_datum'),
            count_beitrag=Count(
                "bplanbeteiligung__comments",
                filter=Q(bplanbeteiligung__comments__toeb=F(
                    "toebunit__id")),
                distinct=True,
            ),
            # beitrag_erfasst = ExpressionWrapper(
            #    Q(bplanbeteiligung__comments__toeb=F("toebunit__id")),
            #    output_field=BooleanField(),
            # ),
            beitrag_erfasst=Exists(kommentar_existiert),
            count_beitrag_attachments=Count(
                "bplanbeteiligung__comments__attachments",
                filter=Q(bplanbeteiligung__comments__toeb=F(
                    "toebunit__id")),
                distinct=True,
            ),
            # id eines vorhandenen beitrags
            # beitrag_ids=F('bplanbeteiligung__comments__id'),
            beitrag_ids=beitrag_json_aggregation(),
            gemeinden=organization_json_aggregation(
                plantyp='bplan', beteiligung=True),
        ).annotate(
            status=Case(
                When(
                    bplanbeteiligung__end_datum__lt=timezone.now(),
                    then=3,
                ),
                When(
                    Q(bplanbeteiligung__start_datum__lte=timezone.now()) & Q(
                        bplanbeteiligung__end_datum__gte=timezone.now()),
                    then=2,
                ),
                When(
                    Q(bplanbeteiligung__bekanntmachung_datum__lte=timezone.now()) & Q(
                        bplanbeteiligung__start_datum__gte=timezone.now()),
                    then=1,
                ),
                default=0,
            ),
        )
        kommentar_existiert = FPlanBeteiligungBeitrag.objects.filter(
            fplan_beteiligung__id=OuterRef('fplanbeteiligung__id'),
            toeb=OuterRef('toebunit__id')
        )
        beteiligungen_fplaene = beteiligungen_fplaene.annotate(
            xplan_name=F('fplanbeteiligung__fplan__name'),
            plantyp=Value('FPlan'),
            beteiligung_typ=F('fplanbeteiligung__typ'),
            beteiligung_id=F('fplanbeteiligung__id'),
            xplan_id=F('fplanbeteiligung__fplan__id'),
            toeb_unit_name=F('toebunit__name'),
            toeb_unit_orga_name=F('toebunit__organization__name'),
            toeb_unit_id=F('toebunit__id'),
            end_datum=F('fplanbeteiligung__end_datum'),
            count_beitrag=Count(
                "fplanbeteiligung__comments",
                filter=Q(fplanbeteiligung__comments__toeb=F(
                    "toebunit__id")),
                distinct=True,
            ),
            beitrag_erfasst=Exists(kommentar_existiert),
            # beitrag_erfasst = ExpressionWrapper(
            #    Q(fplanbeteiligung__comments__toeb=F("toebunit__id")),
            #    output_field=BooleanField(),
            # ),
            count_beitrag_attachments=Count(
                "fplanbeteiligung__comments__attachments",
                filter=Q(fplanbeteiligung__comments__toeb=F(
                    "toebunit__id")),
                distinct=True,
            ),
            # id eines vorhandenen beitrags - hier brauchen wir eine aggregat funktion
            beitrag_ids=beitrag_json_aggregation(plantyp='fplan'),
            gemeinden=organization_json_aggregation(
                plantyp='fplan', beteiligung=True),
        ).annotate(
            status=Case(
                When(
                    fplanbeteiligung__end_datum__lt=timezone.now(),
                    then=3,
                ),
                When(
                    Q(fplanbeteiligung__start_datum__lte=timezone.now()) & Q(
                        fplanbeteiligung__end_datum__gte=timezone.now()),
                    then=2,
                ),
                When(
                    Q(fplanbeteiligung__bekanntmachung_datum__lte=timezone.now()) & Q(
                        fplanbeteiligung__start_datum__gte=timezone.now()),
                    then=1,
                ),
                default=0,
            )
        )
        # Info:
        # union(), intersection(), and difference() return model instances of the type of the first QuerySet even if the arguments are QuerySets of other models. Passing different models works as long as the SELECT list is the same in all QuerySets (at least the types, the names don’t matter as long as the types in the same order).
        # https://pythonguides.com/union-operation-on-models-django/
        # all=True: die beiden Hälften sind durch plantyp zu unterscheiden, ein DISTINCT
        # über beide wäre reine Mehrarbeit — die Gruppierung läuft über die Kennung der
        # Zuweisung, jede Zeile der Vereinigung ist ohnehin eindeutig.
        beteiligungen_plaene = beteiligungen_bplaene.union(
            beteiligungen_fplaene, all=True).order_by('end_datum')
        return beteiligungen_plaene


# from reportlab.pdfgen import canvas
# from reportlab.platypus import BaseDocTemplate


# Imports für pydantic und reportlab-Konverter

# TipTap Logikmodell für pydantic

class TipTapMark(BaseModel):
    type: str
    attrs: Optional[Dict[str, Any]] = None


class TipTapNode(BaseModel):
    type: str
    attrs: Optional[Dict[str, Any]] = Field(default_factory=dict)
    content: Optional[List[TipTapNode]] = None
    text: Optional[str] = None
    marks: Optional[List[TipTapMark]] = None


TipTapNode.model_rebuild()


class TipTapToReportLab:
    """
    Klasse um ein TipTap json in ein Reportlab-Objekt zu überführen
    """

    def __init__(self):
        self.styles = getSampleStyleSheet()
        # TODO - overwrite with smaller version

    def convert_to_elements(self, doc_node: TipTapNode) -> List[Any]:
        elements = []
        if doc_node.content:
            for child in doc_node.content:
                res = self._process_node(child)
                if res:
                    elements.extend(res if isinstance(res, list) else [res])
        return elements

    def _process_node(self, node: TipTapNode):
        handlers = {"paragraph": self._handle_paragraph,
                    "heading": self._handle_heading,
                    "bulletList": self._handle_list,
                    "orderedList": self._handle_list,
                    "horizontalRule": lambda n: [HRFlowable(width="100%"), Spacer(1, 0.4*cm)]}
        handler = handlers.get(node.type)
        return handler(node) if handler else None

    def _get_styled_text(self, nodes: Optional[List[TipTapNode]]) -> str:
        if not nodes:
            return ""
        result = ""
        for n in nodes:
            if n.type == "text" and n.text:
                t = n.text.replace("&", "&amp;").replace(
                    "<", "&lt;").replace(">", "&gt;")
                if n.marks:
                    for m in n.marks:
                        if m.type == "bold":
                            t = f"<b>{t}</b>"
                        elif m.type == "italic":
                            t = f"<i>{t}</i>"
                        elif m.type == "link":
                            # Der Verweis kommt aus dem Rich-Text-Editor, ist also
                            # Nutzereingabe: Schema-Prüfung und Flucht, sonst bricht er
                            # aus dem href-Wert aus. Ein unzulässiges Ziel bleibt
                            # schlichter Text — ein Ersatzwert wie "#" wäre für reportlab
                            # ein internes Ziel und hätte das PDF beim Schreiben platzen
                            # lassen (helper/pdf_bericht.py)
                            ziel = bericht_link(m.attrs.get("href") if m.attrs else None)
                            if ziel:
                                t = f'<a href="{ziel}" color="blue"><u>{t}</u></a>'
                result += t
        return result

    def _handle_heading_old(self, node: TipTapNode):
        level = node.attrs.get("level", 1) if node.attrs else 1
        raw_text = self._get_styled_text(node.content)
        style = self.styles.get(f"Heading{level}", self.styles["Heading1"])

        # KEY-GENERIERUNG
        bookmark_key = f"target_{uuid.uuid4().hex[:6]}"

        # DER TRICK: Wir betten einen Anker-Tag im Text ein
        anchored_text = f'<a name="{bookmark_key}"/>{raw_text}'
        p = Paragraph(anchored_text, style)

        # Metadaten für MyDocTemplate - TODO: wird aktuell nicht genutzt
        p.bookmarkKey = bookmark_key
        p.tocText = raw_text
        p.tocLevel = level - 1

        return [p, Spacer(1, 0.3*cm)]

    def _handle_heading(self, node: TipTapNode):
        level = node.attrs.get("level", 1) if node.attrs else 1
        raw_text = self._get_styled_text(node.content)

        # Fallback, falls Heading-Level nicht im Stylesheet existiert
        style_name = f"Heading{level}"
        if style_name not in self.styles:
            style_name = "Heading2"  # Fallback auf Heading 2

        style = self.styles[style_name]
        # TODO: wird aktuell nicht genutzt
        bookmark_key = f"target_{uuid.uuid4().hex[:6]}"
        anchored_text = f'<a name="{bookmark_key}"/>{raw_text}'
        p = Paragraph(anchored_text, style)

        p.bookmarkKey = bookmark_key
        p.tocText = raw_text
        p.tocLevel = level - 1

        return [p, Spacer(1, 0.3*cm)]

    def _handle_paragraph(self, node: TipTapNode):
        return [Paragraph(self._get_styled_text(node.content), self.styles["Normal"]), Spacer(1, 0.2*cm)]

    def _handle_list(self, node: TipTapNode):
        items = []
        for li in (node.content or []):
            # Alle Flowables eines ListItems sammeln (z.B. Paragraph + Spacer)
            li_elements = []
            if li.content:
                for child in li.content:
                    res = self._process_node(child)
                    if res:
                        # Sicherstellen, dass wir eine flache Liste von Flowables haben
                        li_elements.extend(
                            res if isinstance(res, list) else [res])

            # Ein ListItem mit den gesammelten Flowables erstellen
            items.append(ListItem(li_elements))

        # bulletType 'bullet' für BulletList, '1' für OrderedList
        bullet = '1' if node.type == 'orderedList' else 'bullet'
        return [ListFlowable(items, bulletType=bullet, leftIndent=20), Spacer(1, 0.2*cm)]

    def _handle_list_old(self, node: TipTapNode):
        items = [ListItem([self._process_node(c) for c in (li.content or [])])
                 for li in (node.content or [])]
        return [ListFlowable(items, bulletType='bullet', leftIndent=20), Spacer(1, 0.2*cm)]


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states = []
        self._url = ''

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            self.draw_qr_code()
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_qr_code(self):
        widthPage, heightPage = self._pagesize  # Aktuelle Maße der Seite
        size = 2 * cm
        qr_code = qr.QrCodeWidget(self.url)
        # Berechnung der Skalierung basierend auf der gewünschten Größe
        bounds = qr_code.getBounds()
        width = bounds[2] - bounds[0]
        height = bounds[3] - bounds[1]
        scale = size / width
        # Zeichnung erstellen
        d = Drawing(size, size, transform=[scale, 0, 0, scale, 0, 0])
        d.add(qr_code)
        # Auf dem Canvas rendern
        d.drawOn(self, widthPage - 3 * cm, heightPage - 2 * cm)

    def draw_page_number(self, page_count):
        width, height = self._pagesize  # Aktuelle Maße der Seite
        line_y_b = 2.0 * cm  # Höhe der unteren Linie
        self.setLineWidth(0.5)
        self.setFont("Helvetica", 7)
        # Die Linie unterhalb des Headers
        self.line(2 * cm, height - 2 * cm, width - 2 * cm, height - 2 * cm)
        # Header
        if settings.XPLANUNG_LIGHT_VERSION:
            version = settings.XPLANUNG_LIGHT_VERSION
        else:
            version = 'unknown'
        self.drawString(2.0 * cm, height - 1.7 * cm,
                        'XPlanung-light (V ' + version + ') - ' + self.url)
        # Die Linie oberhalb des Footers
        self.line(2 * cm, line_y_b, width - 2 * cm, line_y_b)
        self.setFont("Helvetica", 9)
        # Seitennummerierung
        self.drawString(width - 3 * cm, 1.2 * cm,
                        f"Seite {self._pageNumber} von {page_count}")
        # Datum
        now = datetime.now()
        self.drawString(1.5 * cm, 1.2 * cm, "Erstellt am: " +
                        now.strftime("%Y-%m-%d, %H:%M:%S"))


class MyDocTemplate(BaseDocTemplate):
    """
    Basis Template - ggf. BaseDocTemplate - dann kann man zwischen Hoch- und Querformat wechseln.
    Gemini hilft ;-)
    """

    def __init__(self, filename, **kw):
        # Initialisierung der Basisklasse
        super().__init__(filename, **kw)
        # 1. Gemeinsame Einstellungen
        padding = 2 * cm
        # 2. Frames definieren
        # Hochformat Frame
        self.frame_portrait = Frame(
            padding, padding,
            self.pagesize[0] - 2*padding, self.pagesize[1] - 2*padding,
            id='frame_p'
        )
        # Querformat Frame
        ls_width, ls_height = landscape(self.pagesize)
        self.frame_landscape = Frame(
            padding, padding,
            ls_width - 2*padding, ls_height - 2*padding,
            id='frame_l'
        )
        # 3. PageTemplates erstellen
        template_p = PageTemplate(
            id='Portrait',
            frames=self.frame_portrait,
            pagesize=self.pagesize
        )
        template_l = PageTemplate(
            id='Landscape',
            frames=self.frame_landscape,
            pagesize=landscape(self.pagesize)
        )
        # 4. Templates beim Dokument registrieren
        self.addPageTemplates([template_p, template_l])


"""    
    def afterFlowable(self, flowable):
        
        if isinstance(flowable, Paragraph) and hasattr(flowable, 'bookmarkKey'):
            # notify(level, text, page, key)
            self.notify('TOCEntry', (flowable.tocLevel, flowable.tocText, self.page, flowable.bookmarkKey))
            # Sidebar-Bookmark direkt im Canvas setzen
            self.canv.addOutlineEntry(flowable.tocText, flowable.bookmarkKey, level=flowable.tocLevel)
"""


# TODO: Noch nicht benötigt - ggf. wenn wir das Navigationsmenu brauchen - scheint bei der reportlab Version von debian 11 etwas tricky zu sein
TOC_REGISTRY = {}


class FinalCanvas(canvas.Canvas):
    """
    Aktuell nicht verwendet
    """

    def __init__(self, *args, **kwargs):
        canvas.Canvas.__init__(self, *args, **kwargs)

    def showPage(self):
        # Seitenzahl für Footer
        self.setFont("Helvetica", 9)
        self.drawCentredString(A4[0]/2, 1.5*cm, f"Seite {self._pageNumber}")
        canvas.Canvas.showPage(self)


class HeadingWithAnchor(Paragraph):
    """
    Aktuell nicht verwendet
    """

    def __init__(self, text, style, key):
        super().__init__(f'<a name="{key}"/>{text}', style)
        self.key = key
        self.text_content = text

    def draw(self):
        # WICHTIG: Hier wird die ECHTE Seitenzahl während des Zeichnens erfasst
        curr_page = self.canv.getPageNumber()
        TOC_REGISTRY[self.key] = {
            'page': curr_page,
            'text': self.text_content
        }

        # Den Punkt im PDF markieren
        self.canv.bookmarkPage(self.key)
        self.canv.addOutlineEntry(self.text_content, self.key, level=0)
        super().draw()


class QRCodeFlowable(Flowable):
    def __init__(self, data="https://www.geoportal.rlp.de", size=3*cm):
        super().__init__()
        self.data = data
        self.size = size

    def draw(self):
        # QR-Code generieren
        qr_code = qr.QrCodeWidget(self.data)

        # Berechnung der Skalierung basierend auf der gewünschten Größe
        bounds = qr_code.getBounds()
        width = bounds[2] - bounds[0]
        height = bounds[3] - bounds[1]
        scale = self.size / width

        # Zeichnung erstellen
        d = Drawing(self.size, self.size, transform=[scale, 0, 0, scale, 0, 0])
        d.add(qr_code)

        # Auf dem Canvas rendern
        d.drawOn(self.canv, 0, 0)

    def wrap(self, availWidth, availHeight):
        # Dem DocTemplate mitteilen, wie viel Platz wir brauchen
        return self.size, self.size


class PdfBeteiligungBeitraege(MyDocTemplate):
    def __init__(self, filename, beteiligung, plantyp, absolute_url, request, **kwargs):
        super().__init__(filename, **kwargs)
        self.beteiligung = beteiligung
        self.plantyp = plantyp
        # Übernahme der request Informationen - damit wir die URLs für die Anlagen bauen können
        self.request = request
        # Dinge die wir für das Layout brauchen
        styles = getSampleStyleSheet()
        self.style = styles
        story = []
        self.absolute_url = absolute_url
        # TOC STYLE (WICHTIG: linkToItem=1)
        toc = TableOfContents()
        ps = ParagraphStyle(name='TOC', fontSize=10,
                            textColor=colors.blue, linkToItem=1)
        toc.levelStyles = [ps, ps, ps]
        # STORY BAUEN
        # A. Rahmen / Header / Footer
        # 1. Allgemeine Informationen zum Beteiligungsverfahren
        # Dummy Content Seite 1
        story.append(Paragraph(
            "Informationen zum Online-Beteiligungsverfahren", styles['Heading2']))
        story.append(Paragraph("Stammdaten", styles['Heading3']))
        story.append(HRFlowable())
        qr_link = self.absolute_url
        # print(qr_link)
        # Informationen zum Projekt - hier Beteiligung, Plan , ...
        if self.plantyp == 'bplan':
            content_info_content = "<font size=10><b>" + \
                self.beteiligung.get_typ_display() + " zum Bebauungsplan</b><br/>"
            content_info_content = content_info_content + \
                "\"" + bericht_text(self.beteiligung.bplan.name) + "\"<br/>"
        if self.plantyp == 'fplan':
            content_info_content = "<font size=10><b>" + \
                self.beteiligung.get_typ_display() + " zum Flächennutzungsplan</b><br/>"
            content_info_content = content_info_content + \
                "\"" + bericht_text(self.beteiligung.fplan.name) + "\"<br/>"
        # typ
        content_info_content = content_info_content + "<b>Bekanntmachung:</b> " + \
            str(self.beteiligung.bekanntmachung_datum.strftime('%Y-%m-%d')) + "<br/>"
        content_info_content = content_info_content + "<b>Beginn Beteiligung:</b> " + \
            str(self.beteiligung.start_datum.strftime('%Y-%m-%d')) + "<br/>"
        content_info_content = content_info_content + "<b>Ende Beteiligung:</b> " + \
            str(self.beteiligung.end_datum.strftime('%Y-%m-%d')) + "<br/></font>"
        content_info_paragraph_style = self.style['Normal']
        content_info_flowable = Paragraph(
            content_info_content, content_info_paragraph_style)
        story.append(content_info_flowable)
        story.append(HRFlowable())
        # story.append(Spacer(1, 1*cm))
        story.append(
            Paragraph("Publizierter Beschreibungstext", styles['Heading3']))
        story.append(HRFlowable())
        # story.append(HRFlowable(color='#ff0066', dash=(10, 5)))
        if beteiligung.beschreibung:
            doc_model = TipTapNode.model_validate(beteiligung.beschreibung)
            elements = TipTapToReportLab().convert_to_elements(doc_model)
            story.extend(elements)
        story.append(HRFlowable())
        story.append(PageBreak())
        # 2. Liste mit den abgegebenen Online-Beteiligungen
        story.append(Paragraph("Liste der Beiträge", styles['Heading3']))
        # Tabelle mit den abgegebenen Online-Beteiligungen:
        table_grid = [["Lfd. Nr.", "Datum/Zeit",
                       "Titel", "EMail", "# Anlagen"]]
        # Selektion der Objekte
        if plantyp == 'bplan':
            beteiligung_beitraege = BPlanBeteiligungBeitrag.objects.filter(bplan_beteiligung=beteiligung).annotate(
                last_changed=Subquery(
                    BPlanBeteiligungBeitrag.history.filter(id=OuterRef("pk")).order_by(
                        '-history_date').values('history_date')[:1]
                ),
                created=Subquery(
                    BPlanBeteiligungBeitrag.history.filter(id=OuterRef("pk")).order_by(
                        'history_date').values('history_date')[:1]
                ),
                count_attachments=Count('attachments', distinct=True)
            )
        if plantyp == 'fplan':
            beteiligung_beitraege = FPlanBeteiligungBeitrag.objects.filter(fplan_beteiligung=beteiligung).annotate(
                last_changed=Subquery(
                    FPlanBeteiligungBeitrag.history.filter(id=OuterRef("pk")).order_by(
                        '-history_date').values('history_date')[:1]
                ),
                created=Subquery(
                    FPlanBeteiligungBeitrag.history.filter(id=OuterRef("pk")).order_by(
                        'history_date').values('history_date')[:1]
                ),
                count_attachments=Count('attachments', distinct=True)
            )
        description_paragraph_style = copy.deepcopy(self.style['Normal'])
        description_paragraph_style.alignment = 0
        description_paragraph_style.fontSize = 8
        for beteiligung_beitrag in beteiligung_beitraege:
            # if not beteiligung_beitrag.email:
            #    beteiligung_beitrag.email = "dummy@example.com"
            # Der Titel geht als Paragraph ins Markup und wird geflochten; die E-Mail
            # daneben ist eine einfache Zeichenketten-Zelle, die zeichnet reportlab
            # als Wortlaut - eine Flucht dort wäre als &lt; zu lesen
            table_grid.append([beteiligung_beitrag.id, beteiligung_beitrag.last_changed.strftime('%Y-%m-%d %H:%M'), Paragraph(
                bericht_text(beteiligung_beitrag.titel), description_paragraph_style), beteiligung_beitrag.email, beteiligung_beitrag.count_attachments])
        total_paragraph_style = copy.deepcopy(self.style['Normal'])
        total_paragraph_style.alignment = 2
        total_paragraph_style.fontSize = 8
        story.append(Table(table_grid, repeatRows=1, colWidths=[0.10 * 165 * mm,  0.17 * 165 * mm, 0.20 * 165 * mm, 0.25 * 165 * mm, 0.10 * 165 * mm],  # , 0.15 * 165 * self.mm],
                           style=TableStyle([('GRID', (0, 1), (-1, -1), 0.25, colors.gray),
                                             ('BOX', (0, 0), (-1, -1),
                                              1.0, colors.black),
                                             ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                                             ('ALIGN', (0, 1), (0, -1), 'CENTER'),
                                             ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                                             ('ALIGN', (2, 1), (2, -1), 'RIGHT'),
                                             ('ALIGN', (3, 1), (3, -1), 'CENTER'),
                                             ('ALIGN', (4, 1), (4, -1), 'RIGHT'),
                                             ('FONTSIZE', (0, 1), (-1, -1), 8),
                                             ])))
        # story.append(Paragraph("Legende", styles['Heading4']))
        story.append(PageBreak())
        # Beiträge anfügen - eine Seite pro Beitrag - nochmal iterieren
        i = 0
        count_beitraege = len(beteiligung_beitraege)
        for beteiligung_beitrag in beteiligung_beitraege:
            i = i + 1
            story.append(Paragraph("Beitrag lfd Nr.: " +
                         str(beteiligung_beitrag.id), styles['Heading3']))
            story.append(HRFlowable())
            # Titel, EMail, erstellt, letzte Änderung
            metadaten = ""
            metadaten = metadaten + "<b>Titel:</b> " + \
                bericht_text(beteiligung_beitrag.titel) + "<br/>"
            metadaten = metadaten + "<b>EMail:</b> " + \
                bericht_text(beteiligung_beitrag.email) + "<br/>"
            metadaten = metadaten + "<b>Erstellt:</b> " + \
                str(beteiligung_beitrag.created.strftime(
                    '%Y-%m-%d %H:%M')) + "<br/>"
            metadaten = metadaten + "<b>Letzte Änderung:</b> " + \
                str(beteiligung_beitrag.last_changed.strftime(
                    '%Y-%m-%d %H:%M')) + "<br/>"
            metadaten_paragraph_style = self.style['Normal']
            metadaten_flowable = Paragraph(
                metadaten, metadaten_paragraph_style)
            story.append(metadaten_flowable)
            story.append(HRFlowable())
            story.append(Paragraph("Beschreibung: ", styles['Heading3']))
            story.append(HRFlowable())
            doc_model = TipTapNode.model_validate(
                beteiligung_beitrag.beschreibung)
            elements = TipTapToReportLab().convert_to_elements(doc_model)
            story.extend(elements)
            story.append(HRFlowable())
            story.append(Paragraph("Anlagen: ", styles['Heading3']))
            story.append(HRFlowable())
            if beteiligung_beitrag.count_attachments != 0:
                content = []
                for anlage in beteiligung_beitrag.attachments.all():
                    anlage_url = self.request.build_absolute_uri(reverse(
                        'beteiligung-beitrag-attachment-download', kwargs={'plantyp': self.plantyp, 'pk': anlage.id}))
                    if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
                        anlage_url = anlage_url.replace('http://', 'https://')
                    anlage_text = (str(anlage.id) + " - " + bericht_text(anlage.name) + " (" +
                                   anlage.get_typ_display() + ") - " +
                                   bericht_text(os.path.basename(anlage.attachment.file.name)) + " (" +
                                   filesizeformat(anlage.attachment.file.size) + ")")
                    anlage_ziel = bericht_link(anlage_url)
                    if anlage_ziel:
                        anlage_text = ('<link href="' + anlage_ziel + '" color="blue">' +
                                       anlage_text + "</link>")
                    content.append(ListItem(Paragraph(anlage_text)))
                list = ListFlowable(content, bulletType='bullet')
                story.append(list)
            else:
                story.append(Paragraph("- keine -"))
            # Beschreibung - RTF
            # Anlagen - Name, link? - bevor der letzte Beitrag ausgegeben wird, muss der Wechsel auf landscape angekündigt werden - sonst gibt es eine Leerseite zuviel!
            if i == count_beitraege:
                # Wechsel ankündigen: Das nächste Template soll 'Landscape' sein
                story.append(NextPageTemplate('Landscape'))
            story.append(PageBreak())
        # Überschrift für Abwägungstabelle
        story.append(Paragraph("Abwägungstabelle", styles['Heading3']))
        # Tabelle mit den jeweiligen Stellungnahmen - die sind nach Beitrag sortiert!
        table_grid = [[Paragraph("Lfd. Nr. Beitrag - Stellungnahme", description_paragraph_style), Paragraph("Name", description_paragraph_style), Paragraph("Zeitstempel", description_paragraph_style), Paragraph("Inhalt der Anregungen",
                                                                                                                                                                                                                    description_paragraph_style), Paragraph("Stellungnahme der Verwaltung (Abwägungsprozess)", description_paragraph_style), Paragraph("Berücksichtigung in der Planung (Abwägungsergebnis)", description_paragraph_style)]]
        # Nur die Beiträge, die bestätigt sind und nicht zurückgezogen wurden
        for beteiligung_beitrag in beteiligung_beitraege:
            # table_grid.append([beteiligung_beitrag.id, beteiligung_beitrag.last_changed.strftime('%Y-%m-%d %H:%M'), Paragraph(beteiligung_beitrag.titel, description_paragraph_style), beteiligung_beitrag.email, beteiligung_beitrag.count_attachments])
            if plantyp == 'bplan':
                stellungnahmen = BPlanBeitragStellungnahme.objects.filter(
                    beitrag=beteiligung_beitrag.id)
            if plantyp == 'fplan':
                stellungnahmen = FPlanBeitragStellungnahme.objects.filter(
                    beitrag=beteiligung_beitrag.id)
            for stellungnahme in stellungnahmen:
                bezug_beitrag_mixed = TipTapToReportLab().convert_to_elements(
                    TipTapNode.model_validate(stellungnahme.bezug_beitrag))
                stellungnahme_mixed = TipTapToReportLab().convert_to_elements(
                    TipTapNode.model_validate(stellungnahme.stellungnahme))
                if beteiligung_beitrag.email is None:
                    beteiligung_beitrag.email = "Email nicht erfasst oder nicht interpretierbar"
                # Keine "is None"-Fallbacks für bezug_beitrag_mixed/stellungnahme_mixed:
                # convert_to_elements liefert stets eine Liste (leer bei leerem Inhalt),
                # die Prüfungen waren damit unerreichbar.
                # table_grid.append([beteiligung_beitrag.id, beteiligung_beitrag.last_changed.strftime('%Y-%m-%d %H:%M'), Paragraph(beteiligung_beitrag.email, description_paragraph_style), bezug_beitrag_mixed, stellungnahme_mixed, Paragraph(stellungnahme.beruecksichtigung, description_paragraph_style)])
                table_grid.append([Paragraph(str(beteiligung_beitrag.id) + " - " + str(stellungnahme.id), description_paragraph_style), Paragraph(bericht_text(beteiligung_beitrag.email), description_paragraph_style), Paragraph(beteiligung_beitrag.last_changed.strftime(
                    '%Y-%m-%d %H:%M'), description_paragraph_style), bezug_beitrag_mixed, stellungnahme_mixed, Paragraph(str(stellungnahme.beruecksichtigung).replace('[', '').replace(']', '').replace("'", ""), description_paragraph_style)])
        # Wechsel zu Querformat!
        story.append(Table(table_grid, repeatRows=1, colWidths=[20 * mm,  35 * mm, 20 * mm, 80 * mm, 100 * mm, 22 * mm],
                           style=TableStyle([('GRID', (0, 0), (-1, -1), 0.25, colors.black),
                                             ('BACKGROUND', (0, 0),
                                              (-1, 0), colors.lightgrey),
                                             ('BOX', (0, 0), (-1, -1),
                                              1.0, colors.black),
                                             # first row - header
                                             ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                                             # first row - header
                                             ('VALIGN', (0, 0), (-1, 0), 'TOP'),
                                             # whole table
                                             ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
                                             # whole table
                                             ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                                             ('FONTSIZE', (0, 1), (-1, -1), 8),
                                             ])))
        story.append(Paragraph("Legende TBD", styles['Heading4']))
        story.append(PageBreak())
        # https://stackoverflow.com/questions/3448365/pdf-image-in-pdf-document-using-reportlab-python
        # https://gis.stackexchange.com/questions/185289/arcpy-creating-multi-page-table-pdf-with-reportlab-pypdf2
        # https://www.geeksforgeeks.org/python/creating-pdf-documents-with-python/
        canvasmaker = NumberedCanvas
        canvasmaker.url = qr_link
        self.multiBuild(story, canvasmaker=canvasmaker)

    def build_story(data_list, mode="final"):
        """
        Nur ein Test - aktuell nicht verwendet!
        """
        styles = getSampleStyleSheet()
        story = []

        # --- INHALTSVERZEICHNIS ---
        story.append(Paragraph("Inhaltsverzeichnis", styles['Heading1']))
        story.append(Spacer(1, 10))

        if mode == "discovery":
            # Im ersten Lauf wissen wir die Seiten noch nicht -> Platzhalter
            story.append(Spacer(1, 5*cm))
        else:
            # Im zweiten Lauf nutzen wir die gefüllte TOC_REGISTRY
            for key in [item['id'] for item in data_list]:
                if key in TOC_REGISTRY:
                    entry = TOC_REGISTRY[key]
                    link = f'<a href="#{key}" color="blue">{entry["text"]}</a>'
                    # Rechtsbündige Seitenzahl via Tabulator-Simulation (oder Tabelle)
                    story.append(Paragraph(
                        f"{link} .......................... Seite {entry['page']}", styles['Normal']))
        story.append(PageBreak())
        # --- CONTENT ---
        for item in data_list:
            story.append(HeadingWithAnchor(
                item['title'], styles['Heading1'], item['id']))
            story.append(Paragraph(item['content'], styles['Normal']))
            story.append(PageBreak())
        return story


class BeteiligungPdfView(DetailView):
    model = None
    planmodel = None
    beteiligung = None
    plantyp = None

    # Hinweis: Ein get_queryset wurde entfernt. Dieser View überschreibt get()
    # vollständig und ruft nie get_object() auf – ein get_queryset wäre damit
    # unerreichbar. Die Zugriffsprüfung liegt bewusst und allein in get().

    def get_absolute_url(self):
        if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
            return self.request.build_absolute_uri(reverse('beteiligungbeitrag-list-pdf', kwargs={'plantyp': self.plantyp, 'planid': self.plan.id, 'beteiligungid': self.beteiligung.id})).replace('http://', 'https://')
        else:
            return self.request.build_absolute_uri(reverse('beteiligungbeitrag-list-pdf', kwargs={'plantyp': self.plantyp, 'planid': self.plan.id, 'beteiligungid': self.beteiligung.id}))

    def dispatch(self, request, *args, **kwargs):
        # Hier sind die Parameter aus der re_path verfügbar:
        self.plantyp = kwargs.get('plantyp')
        # print(str(self.plantyp))
        if self.plantyp == 'bplan':
            self.model = BPlanBeteiligung
            self.planmodel = BPlan
        if self.plantyp == 'fplan':
            self.model = FPlanBeteiligung
            self.planmodel = FPlan
        self.beteiligung = get_object_or_404(
            self.model, pk=kwargs['beteiligungid'], **{f"{self.plantyp}_id": kwargs['planid']})
        # self.beteiligung = self.model.objects.get(pk=kwargs['beteiligungid'])
        self.plan = get_object_or_404(self.planmodel, pk=kwargs['planid'])
        # print(self.beteiligung)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        access_allowed = False
        if self.request.user.is_superuser == False:
            for gemeinde in self.plan.gemeinde.all():
                for user in gemeinde.admin_orga_users.all():
                    if user.user == self.request.user and user.is_admin:
                        access_allowed = True
        else:
            access_allowed = True
        if access_allowed == False:
            return HttpResponse("403 Forbidden", status=403)
        # self.beteiligung steht hier stets – sonst hätte schon dispatch mit
        # get_object_or_404 abgebrochen; ein zusätzliches 404-Argument war toter Code
        pdf_buffer = BytesIO()
        # Starte Generierung
        PdfBeteiligungBeitraege(pdf_buffer, beteiligung=self.beteiligung, plantyp=self.plantyp,
                                absolute_url=self.get_absolute_url(), request=self.request)
        pdf_buffer.seek(0)
        response = FileResponse(pdf_buffer,
                                as_attachment=True,
                                filename='beteiligung_' + str(self.beteiligung.id) + '.pdf')
        return response
