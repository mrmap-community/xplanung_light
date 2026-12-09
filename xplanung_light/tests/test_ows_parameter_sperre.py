"""
Tests für die Parametersperre der OWS-Views (externer Audit 9.12.2026, Befund 1).

Die vier OWS-Views in views/views.py geben jede Query-Parameterzeile an
mapscript.OWSRequest.setParameter weiter. SLD und SLD_BODY sind damit Durchreiche
für MapServer: bei einer URL holt MapServer die Datei selbst. Gemessen an MapServer
8.4 mit einem Lauscher auf 127.0.0.1 (Testbank, echter MapServer): die Anfrage ging
an den Lauscher, und der Arbeiter hing 30 s in
``msHTTPExecuteRequests(): HTTP request error. HTTP: TIMEOUT of 30 seconds exceeded``.
Ein anonymer Aufruf kann damit Ziele im internen Netz anfragen und die
sync-Worker hinter Gunicorn blockieren.

MapServer selbst bietet dafür keinen Schalter: die Konfigurationsoptionen dieser
Fassung (MS_MAP_NO_PATH, MS_TEMPPATH und Verwandte, nachgesehen mit ``strings`` in
libmapserver.so.2) kennen kein Gegenstück, und der im Audit vorgeschlagene
Metadatenschlüssel ``ows_sld_enabled`` kommt in dieser Fassung nicht vor. Die Sperre
sitzt deshalb in views/obergrenzen.py und muss vor setParameter greifen — das prüft
dieses Modul mit gemocktem MapServer, wie test_views_ows.py es hält.
"""
import os
from unittest.mock import patch

from django.contrib.gis.geos import GEOSGeometry
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from xplanung_light.models import BPlan, FPlan
from xplanung_light.models import AdministrativeOrganization as Orga
from xplanung_light.tests.test_views_ows import VIEWS, fake_mapscript

GEOM = "POLYGON((0 0, 0 1, 1 1, 1 0, 0 0))"

# Die Schreibparameter in allen Schreibweisen, die ein Client wählen kann
SCHREIBPARAMETER = ("SLD", "sld", "sLd", "SLD_BODY", "sld_body", "Sld_Body")

FERNE_URL = "http://127.0.0.1:9/x.sld"


def gesetzte_parameter(ms):
    """Namen und Werte aller Parameter, die die View dem MapServer gesetzt hat."""
    return [call.args for call in ms.OWSRequest.return_value.setParameter.call_args_list]


class HelferSperreTests(SimpleTestCase):
    """
    Die Sperre aus views/obergrenzen.py direkt.
    """

    def test_schreibparameter_werden_unabhaengig_von_der_schreibweise_entfernt(self):
        """
        Was wird geprüft:
            verwerfe_ows_schreibparameter über alle Schreibweisen von SLD und
            SLD_BODY, zusammen mit unverfänglichen Parametern.

        Warum:
            Die Views vergleichen Parameternamen Groß-/Kleinschreibung unabhängig
            (siehe info_format); eine Sperre, die nur die kanonische Schreibung
            kennt, wäre mit ?sLd=... umgangen.

        Erwartung:
            Beide Parameter sind nach dem Aufruf weg, REQUEST und LAYERS bleiben,
            und die Funktion meldet die entfernten Namen.
        """
        from xplanung_light.views.obergrenzen import verwerfe_ows_schreibparameter
        for parameter in SCHREIBPARAMETER:
            with self.subTest(parameter=parameter):
                qs = {"REQUEST": ["GetMap"], "LAYERS": ["bplan"], parameter: [FERNE_URL]}
                entfernt = verwerfe_ows_schreibparameter(qs)
                self.assertEqual([entfernt], [[parameter]])
                self.assertNotIn(parameter.lower(),
                                 [name.lower() for name in qs])
                self.assertIn("REQUEST", qs)
                self.assertIn("LAYERS", qs)

    def test_unverfaengliche_parameter_bleiben_stehen(self):
        """
        Was wird geprüft:
            Eine normale Kartenanfrage und eine WFS-GetFeature-Anfrage mit FILTER.

        Warum:
            Die Sperre darf keine funktionierende Abfrage entwaffnen. WFS-FILTER ist
            Kern von GetFeature und holt keine fremde URL — er muss durchgehen,
            sonst wäre der Objektdienst kaputt.

        Erwartung:
            Kein einziger Parameter verschwindet, die Rückgabe ist leer.
        """
        from xplanung_light.views.obergrenzen import verwerfe_ows_schreibparameter
        for qs in (
            {"SERVICE": ["WMS"], "REQUEST": ["GetMap"], "LAYERS": ["bplan"],
             "BBOX": ["6,50,7,51"], "WIDTH": ["100"], "HEIGHT": ["100"]},
            {"SERVICE": ["WFS"], "REQUEST": ["GetFeature"], "TYPENAME": ["BPlan.1"],
             "FILTER": ["<Filter><PropertyIsEqualTo/></Filter>"]},
        ):
            with self.subTest(request=qs["REQUEST"][0]):
                vorher = dict(qs)
                self.assertEqual(verwerfe_ows_schreibparameter(qs), [])
                self.assertEqual(qs, vorher)


class OwsViewsSperreTests(TestCase):
    """
    Jede der vier Views mit gemocktem MapServer: was kommt bei MapServer an?
    """

    def setUp(self):
        cache.clear()
        self.ms = fake_mapscript(self._start(patch(f"{VIEWS}.mapscript")))
        self.gen = self._start(patch(f"{VIEWS}.MapfileGenerator")).return_value
        self.gen.generate_mapfile.return_value = "MAP\nEND"
        self.gen.generate_mapfile_all_orgas_xplan.return_value = "MAP\nEND"
        self._start(patch.dict(os.environ))

        self.bplan = BPlan.objects.create(name="BPlan Sperre",
                                          geltungsbereich=GEOSGeometry(GEOM),
                                          public=True)
        self.fplan = FPlan.objects.create(name="FPlan Sperre",
                                          geltungsbereich=GEOSGeometry(GEOM),
                                          public=True)
        self.orga = Orga.objects.create(name="OG Schilda", ls="07", ks="316", gs="001")

    def _start(self, patcher):
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def _abfrage(self):
        """Die Parameter, mit der jede der vier Views angefagt wird."""
        return {"SERVICE": "WMS", "REQUEST": "GetMap", "LAYERS": "sperrenprobe",
                "SLD": FERNE_URL, "SLD_BODY": "<StyledLayerDescriptor/>"}

    def test_ows_beteiligungen_reicht_sld_nicht_weiter(self):
        """
        Was wird geprüft:
            GET auf /beteiligungen/map/ mit SLD und SLD_BODY.

        Warum:
            Der Beteiligungs-WMS ist anonym erreichbar; der Audit hat ihn mit
            GetMap, GetLegendGraphic und DescribeLayer getestet.

        Erwartung:
            MapServer bekommt die beiden Schreibparameter nicht, die unverfängliche
            Kontrolle (LAYERS) aber wohl.
        """
        self.client.get(reverse("beteiligungen-map"), self._abfrage())
        self._erwarte_keine_schreibparameter()

    def test_ows_organisation_reicht_sld_nicht_weiter(self):
        """
        Was wird geprüft:
            GET auf /organization/<pk>/ows/ mit SLD und SLD_BODY.

        Warum:
            Diese View bedient WMS und WFS zugleich; sie ist der Endpunkt, über den
            die Gemeinde-Dienste in die Portale gehen.

        Erwartung:
            Beide Schreibparameter fehlen bei MapServer.
        """
        self.client.get(reverse("ows", kwargs={"pk": self.orga.pk}), self._abfrage())
        self._erwarte_keine_schreibparameter()

    def test_plan_map_reicht_sld_nicht_weiter(self):
        """
        Was wird geprüft:
            GET auf /bplan/map/ (alle Pläne aller Gemeinden) mit SLD und SLD_BODY.

        Warum:
            Der Übersichtsdienst ist der meistgefragte und anonym erreichbar.

        Erwartung:
            Beide Schreibparameter fehlen bei MapServer.
        """
        self.client.get(reverse("plan-map", kwargs={"plantyp": "bplan"}),
                        self._abfrage())
        self._erwarte_keine_schreibparameter()

    def test_uebersicht_eines_plans_reicht_sld_nicht_weiter(self):
        """
        Was wird geprüft:
            GET auf bplan-overview-map und fplan-overview-map mit SLD und SLD_BODY.

        Warum:
            Die Detailkarten einzelner Pläne laufen durch dieselbe View
            (ows_fplan_overview ruft ows_bplan_overview), haben aber eigene Routen.

        Erwartung:
            Auf beiden Routen fehlen beide Schreibparameter bei MapServer.
        """
        for name, pk in (("bplan-overview-map", self.bplan.pk),
                         ("fplan-overview-map", self.fplan.pk)):
            with self.subTest(route=name):
                self.client.get(reverse(name, kwargs={"pk": pk}), self._abfrage())
                self._erwarte_keine_schreibparameter()

    def test_wfs_filter_durchgeht(self):
        """
        Was wird geprüft:
            WFS GetFeature mit FILTER an der Organisations-View.

        Warum:
            Die Sperre ist eine Ausschlussliste — ein Gegenbeweis, dass sie nicht
            pauschal Parameter schluckt, die der Objektdienst braucht.

        Erwartung:
            FILTER kommt bei MapServer an.
        """
        self.client.get(reverse("ows", kwargs={"pk": self.orga.pk}), {
            "SERVICE": "WFS", "REQUEST": "GetFeature", "VERSION": "1.1.0",
            "TYPENAME": "BPlan.1",
            "FILTER": "<Filter><PropertyIsEqualTo/></Filter>",
        })
        self.assertIn(("FILTER", "<Filter><PropertyIsEqualTo/></Filter>"),
                      gesetzte_parameter(self.ms))

    def _erwarte_keine_schreibparameter(self):
        gesetzt = gesetzte_parameter(self.ms)
        self.assertTrue(gesetzt, "die View hat MapServer gar nichts gesetzt")
        for name, wert in gesetzt:
            self.assertNotIn(name.lower(), ("sld", "sld_body"),
                             "MapServer bekam %s=%s" % (name, wert))
        self.assertIn(("LAYERS", "sperrenprobe"), gesetzt,
                      "unverfängliche Parameter gingen verloren")
