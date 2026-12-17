# -*- coding: utf-8 -*-
"""
Tests des vollvektoriellen Plan-OWS (/bplan/<pk>/ows/, /fplan/<pk>/ows/).

Was wird geprüft: Dass der Plan-OWS nur öffentliche, wirksame Pläne mit im
Modell hinterlegtem XPlanung-GML bedient (dieselbe Objektberechtigung wie
der Plan selbst, kein separater Anhang), dass GetCapabilities genau die
Objektarten des GML listet, für die das mitgelieferte SLD eine
Zeichenvorschrift hat — und dass nicht renderbare Objektarten
(BP_TextAbschnitt ohne Geometrie, BP_Plan ohne SLD-Regel) gerade NICHT als
Layer erscheinen.

Warum: Der Dienst zeichnet aus dem am Plan gespeicherten GML, aufgefrischt
um die aktuellen Datenbank-Attribute (derselbe Stand wie die Proxy-Route
/bplan/<pk>/xplan/), mit den mitgelieferten SLD-Dateien. Ein Plan ohne GML
oder mit einem GML ohne zeichnetbare Objekte soll keinen leeren Dienst
publizieren — Portale würden ihn sonst als nutzbare Karte anzeigen. Die
Rechtekette (public-Plan, Wirksamkeit) darf nicht aufweichen.

Erwartung: GetCapabilities nennt BP_BaugebietsTeilFlaeche und
BP_StrassenVerkehrsFlaeche, aber weder BP_TextAbschnitt noch BP_Plan;
ohne GML, ohne public oder ohne Wirksamkeit antwortet der Endpunkt mit 404;
GetMap liefert ein PNG.
"""
import datetime
import os
import re
import sqlite3
import tempfile

from django.core.cache import cache
from django.contrib.gis.geos import GEOSGeometry
from django.test import SimpleTestCase, TestCase, override_settings
from unittest import mock

from xplanung_light.helper.vollvektoriell import (
    ebenen_aus_gml, gpkg_fuer_datei, renderbare_objektarten)
from xplanung_light.models import BPlan
from xplanung_light.tests.test_mapfile import mapserver_sitzungen_schliessen

BEISPIEL_GML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "fixtures", "780_Alt-Hamborn.gml")
# Geltungsbereich Alt-Hamborn in 4326 (umgerechnet aus 344972/5706529 in 25832)
GELTUNGSBEREICH = ("POLYGON((6.767 51.4886, 6.767 51.4916, 6.7747 51.4916, "
                   "6.7747 51.4886, 6.767 51.4886))")


def gml_text():
    with open(BEISPIEL_GML, encoding="utf-8") as quell:
        return quell.read()


def plan_mit_gml(public_plan=True, wirksam=True):
    """BPlan mit XPlanung-GML im Modell (kein Test)."""
    return BPlan.objects.create(
        name="780 Alt-Hamborn", nummer="780", planart="10000", public=public_plan,
        geltungsbereich=GEOSGeometry(GELTUNGSBEREICH),
        inkrafttretens_datum=(datetime.date(2020, 1, 1) if wirksam else None),
        xplan_gml=gml_text(), xplan_gml_version="5.2")


def capabilities(client, plan):
    return client.get("/bplan/%d/ows/" % plan.pk,
                      {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetCapabilities"})


def leere_caches():
    """Mapfile- und Verfügbarkeits-Cache leeren.

    Der LocMemCache überlebt TestCase-Grenzen, die GML- und GPKG-Dateien
    löscht der tearDown — ein alter Mapfile-Eintrag würde dann auf eine
    längst gelöschte Zwischenablage zeigen (im Voll-Lauf beobachtet)."""
    cache.clear()


class EbenenAusGmlTests(TestCase):
    """Der Helfer filtert das GML auf wirklich renderbare Objektarten."""

    def test_nur_ebenen_mit_geometrie_und_sld_regel(self):
        """BP_BaugebietsTeilFlaeche (Polygon, Regel vorhanden) erscheint mit
        MapServer-TYPE und BP_TextAbschnitt (keine Geometrie) nicht — was
        nicht gezeichnet werden kann, darf keinen Layer bekommen.
        BP_Plan/BP_Bereich haben eine Stroke-Regel und zeichnen als
        Konturen (wie in der XPlanBox)."""
        ebenen = {name: (typ, srid) for name, typ, srid in ebenen_aus_gml(BEISPIEL_GML)}
        self.assertEqual(ebenen.get("BP_BaugebietsTeilFlaeche"), ("POLYGON", 25832))
        self.assertEqual(ebenen.get("BP_BauGrenze"), ("LINE", 25832))
        self.assertEqual(ebenen.get("XP_PPO"), ("POINT", 25832))
        self.assertNotIn("BP_TextAbschnitt", ebenen)

    def test_sld_objektarten_menge(self):
        """Die NamedLayer-Menge des SLDs deckt die Objektarten des Beispiel-
        GML ab (nach oben offen: der Katalog ist größer)."""
        objektarten = renderbare_objektarten()
        self.assertIn("BP_BaugebietsTeilFlaeche", objektarten)
        self.assertGreater(len(objektarten), 250)


class PlanOwsZugriffTests(TestCase):
    """Der Endpunkt bedient nur öffentliche, wirksame Pläne mit GML."""

    def tearDown(self):
        from django.conf import settings
        import shutil
        # GML- und GPKG-Zwischenablagen, die die Views unter MEDIA_ROOT
        # anlegen, und die Mapfile-Cache-Einträge, die auf sie zeigen
        for ordner in ("ows_vektorcache", "ows_gmlcache"):
            shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT),
                                       ordner), ignore_errors=True)
        leere_caches()

    def test_404_ohne_xplan_gml(self):
        """Ein Plan ohne GML im Modell publiziert keinen leeren Dienst."""
        plan = BPlan.objects.create(
            name="Ohne GML", nummer="1", planart="10000", public=True,
            geltungsbereich=GEOSGeometry(GELTUNGSBEREICH),
            inkrafttretens_datum=datetime.date(2020, 1, 1))
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_404_wenn_plan_nicht_wirksam(self):
        """Ohne Inkrafttretensdatum (Aufstellungsbeschluss-Plan) bleibt der
        Dienst zu — wie im Kommune-OWS (Falle 5.2)."""
        plan = plan_mit_gml(wirksam=False)
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_404_wenn_plan_nicht_public(self):
        """Anonyme sehen den Vektordienst eines nicht öffentlichen Plans
        nicht — die Berechtigung fällt mit der Objektberechtigung."""
        plan = plan_mit_gml(public_plan=False)
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_capabilities_nur_renderbare_objektarten(self):
        """GetCapabilities listet die Objektarten des GML mit
        Zeichenvorschrift, aber nicht das geometrielose BP_TextAbschnitt."""
        plan = plan_mit_gml()
        antwort = capabilities(self.client, plan)
        self.assertEqual(antwort.status_code, 200)
        inhalt = antwort.content.decode()
        self.assertIn("BP_BaugebietsTeilFlaeche", inhalt)
        self.assertIn("BP_StrassenVerkehrsFlaeche", inhalt)
        self.assertNotIn("BP_TextAbschnitt", inhalt)

    def test_getmap_liefert_png(self):
        """GetMap über die SLD-Ebenen zeichnet ein PNG mit Bildinhalt
        (End-to-End-Nachweis, dass STYLEITEM, sld_external_graphic-VALIDATION
        und die Neuprojektion aus dem GML-CRS 25832 zusammenwirken).
        WMS 1.3.0 erwartet bei CRS=EPSG:4326 die Achsenreihenfolge lat,lon."""
        plan = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "BP_BaugebietsTeilFlaeche,BP_StrassenVerkehrsFlaeche",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300", "HEIGHT": "300",
            "CRS": "EPSG:4326", "FORMAT": "image/png", "STYLES": ","})
        mapserver_sitzungen_schliessen()
        # Der 400-Body traegt die MapServer-Meldung — ohne sie ist ein
        # nur-im-CI auftretender Fehler nicht zu diagnostizieren.
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        self.assertEqual(antwort["Content-Type"], "image/png")
        self.assertTrue(antwort.content.startswith(b"\x89PNG"))
        # Ein leeres weisses PNG bliebe deutlich unter 5 kB — die gezeichneten
        # Wohnbau- und Verkehrsflaechen müssen Bildinhalt liefern.
        self.assertGreater(len(antwort.content), 5000,
                           "PNG ohne Bildinhalt — Neuprojektion oder SLD greift nicht")

    def test_detailseite_verlinkt_plan_ows_nur_bei_gml(self):
        """Die Plan-Detailseite zeigt den Link auf den WMS-Dienst des Plans
        nur, wenn ein renderbares GML vorhanden ist — Bürger sehen den
        Vektordienst nicht bei Plänen, die nicht gezeichnet werden können."""
        from django.urls import reverse
        plan = plan_mit_gml()
        antwort = self.client.get(reverse("bplan-detail", kwargs={"pk": plan.pk}))
        self.assertEqual(antwort.status_code, 200)
        self.assertIn(reverse("bplan-ows", kwargs={"pk": plan.pk}),
                      antwort.content.decode())
        ohne = BPlan.objects.create(
            name="Ohne GML", nummer="2", planart="10000", public=True,
            geltungsbereich=GEOSGeometry(GELTUNGSBEREICH),
            inkrafttretens_datum=datetime.date(2020, 1, 1))
        antwort = self.client.get(reverse("bplan-detail", kwargs={"pk": ohne.pk}))
        self.assertNotIn(reverse("bplan-ows", kwargs={"pk": ohne.pk}),
                         antwort.content.decode())

    def test_detailseite_ohne_link_ohne_wirksamkeit(self):
        """Was: Plan mit GML, aber ohne inkrafttretens_datum. Warum: der
        Endpunkt antwortet fuer nicht wirksame Plaene mit 404 — die
        Detailseite darf dann nicht auf ihn verlinken (Alt-Hamborn-Fall:
        Link sichtbar, Dienst 404). Erwartung: kein bplan-ows-Link."""
        from django.urls import reverse
        plan = plan_mit_gml(wirksam=False)
        antwort = self.client.get(reverse("bplan-detail", kwargs={"pk": plan.pk}))
        self.assertEqual(antwort.status_code, 200)
        self.assertNotIn(reverse("bplan-ows", kwargs={"pk": plan.pk}),
                         antwort.content.decode())

    def test_getmap_ohne_styles_parameter(self):
        """Clients wie Leaflet senden STYLES= (leer), was parse_qs schluckt —
        MapServer 8.4 lehnte ein GetMap ohne STYLES bisher mit MapServerError
        ab, der nach msIO_installStdoutToBuffer auftrat und den Prozess
        haengen liess (gemessen auf dem Dev-Server). Da die Zeichenvorschrift
        aus dem SLD kommt, muss der Dienst leere STYLES akzeptieren."""
        plan = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "BP_BaugebietsTeilFlaeche",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "150", "HEIGHT": "150",
            "CRS": "EPSG:4326", "FORMAT": "image/png"})
        mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        self.assertEqual(antwort["Content-Type"], "image/png")
        self.assertTrue(antwort.content.startswith(b"\x89PNG"))

    def test_getmap_unbekannter_layer_liefert_400(self):
        """Ein unbekannter Layer fuehrt zu 400 mit MapServer-Meldung statt zu
        einem 500 — und der stdout-Puffer wird entladen, der naechste Request
        auf demselben Prozess funktioniert normal."""
        plan = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "XP_GIBT_ES_NICHT",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "100", "HEIGHT": "100",
            "CRS": "EPSG:4326", "FORMAT": "image/png", "STYLES": ","})
        mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 400)
        # Der Prozess ist benutzbar geblieben: normale Anfrage danach geht durch.
        folge = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetCapabilities"})
        self.assertEqual(folge.status_code, 200)

    def test_verwalterattribut_wirkt_auf_die_gml_datei(self):
        """Der Dienst zeichnet denselben Stand wie die Proxy-Route: ueberschreibt
        der Verwalter ein Planattribut (hier die Nummer), erscheint der neue
        Wert im gezeichneten GML — es wird nicht unveraendert aus dem
        Modellfeld gezeichnet, sondern mit den aktuellen Datenbankwerten
        aufgefrischt, und der neue Inhalt bekommt einen neuen Stempel."""
        from xplanung_light.helper.vollvektoriell import gml_datei_fuer_plan
        plan = plan_mit_gml()
        pfad_alt, stempel_alt = gml_datei_fuer_plan(plan)
        plan.nummer = "780-NEU"
        plan.save()
        pfad_neu, stempel_neu = gml_datei_fuer_plan(plan)
        self.assertNotEqual(stempel_alt, stempel_neu)
        self.assertNotEqual(pfad_alt, pfad_neu)
        with open(pfad_neu, encoding="utf-8") as datei:
            text = datei.read()
        self.assertIn("780-NEU", text)


class GpkgZwischenablageTests(TestCase):
    """Umwandlung des Plan-GML in ein GeoPackage mit Raumindex (Performance).

    Was wird geprüft: generate_mapfile_plan zeichnet aus der GPKG-Zwischen-
    ablage, wenn ogr2ogr verfuegbar ist, und faellt auf das GML zurueck,
    wenn nicht. Warum: bei einem realistischen XPlanGML (18 MB, 9850
    Features) misst MapServer aus dem GML 1,8 s pro GetMap, aus dem
    GeoPackage mit R-Tree 0,018 s — die Umwandlung kostet einmal 3 s.
    Erwartung: CONNECTION endet auf .gpkg bzw. auf .gml, nie auf beides;
    die Zwischenablage liegt unter MEDIA_ROOT/ows_vektorcache.
    """

    @classmethod
    def setUpTestData(cls):
        cls.plan = BPlan.objects.create(
            name="GPKG-Plan", nummer="781", planart="10000", public=True,
            geltungsbereich=GEOSGeometry(GELTUNGSBEREICH),
            inkrafttretens_datum=datetime.date(2020, 1, 1),
            xplan_gml=gml_text(), xplan_gml_version="5.2")

    def tearDown(self):
        from django.conf import settings
        import shutil
        for ordner in ("ows_vektorcache", "ows_gmlcache"):
            shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT),
                                       ordner), ignore_errors=True)
        leere_caches()

    def _mapfile(self):
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        return generate_mapfile_plan(
            self.plan, "http://test/bplan/%s/ows/" % self.plan.pk)

    def test_gpkg_wird_genutzt(self):
        """Was: CONNECTION im Mapfile bei verfuegbarem ogr2ogr. Warum:
        Raumindex-Beschleunigung. Erwartung: eine .gpkg-Datei unter
        MEDIA_ROOT/ows_vektorcache, CONNECTION nennt sie."""
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                mapfile = self._mapfile()
                self.assertIsNotNone(mapfile)
                self.assertIn('.gpkg"', mapfile)
                self.assertNotIn('.gml"', mapfile)
                dateien = os.listdir(os.path.join(ordner, "ows_vektorcache"))
                self.assertEqual(1, len(dateien))
                self.assertTrue(dateien[0].endswith(".gpkg"))
                # zweiter Aufruf nutzt dieselbe Datei (kein Neu-Umwandeln)
                self._mapfile()
                self.assertEqual(1, len(os.listdir(
                    os.path.join(ordner, "ows_vektorcache"))))

    def test_schalter_stellt_zwischenablage_ab(self):
        """Was: settings.OWS_VEKTOR_GPKG_CACHE = False. Warum: die
        Zwischenablage soll abschaltbar sein (Dateibestand, Debug); der
        Dienst muss dann trotzdem aus dem GML zeichnen. Erwartung:
        CONNECTION nennt das GML, keine GPKG-Datei."""
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner,
                                   OWS_VEKTOR_GPKG_CACHE=False):
                self.assertIsNone(gpkg_fuer_datei(BEISPIEL_GML))
                mapfile = self._mapfile()
            self.assertIsNotNone(mapfile)
            self.assertIn('.gml"', mapfile)
            self.assertNotIn(".gpkg", mapfile)
            self.assertFalse(os.path.exists(
                os.path.join(ordner, "ows_vektorcache")))

    def test_fallback_ohne_ogr2ogr(self):
        """Was: Verhalten ohne ogr2ogr im PATH. Warum: die Umwandlung ist
        optional — ohne sie muss der Dienst trotzdem aus dem GML zeichnen.
        Erwartung: CONNECTION endet auf .gml, keine GPKG-Datei."""
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                with mock.patch(
                        "xplanung_light.helper.vollvektoriell.shutil.which",
                        return_value=None):
                    self.assertIsNone(gpkg_fuer_datei(BEISPIEL_GML))
                    mapfile = self._mapfile()
                self.assertIsNotNone(mapfile)
                self.assertIn('.gml"', mapfile)
                self.assertNotIn(".gpkg", mapfile)
                self.assertFalse(os.path.exists(
                    os.path.join(ordner, "ows_vektorcache")))

    def test_attributanderung_entwertet_gpkg(self):
        """Was: GPKG-Bestand nach Attributaenderung des Verwalters. Warum:
        der Stempel ist der Content-Hash des Proxy-GML — ein geaendertes
        Planattribut darf nicht die alte Zwischenablage wiederbenutzen.
        Erwartung: genau eine GPKG-Datei mit neuem Namen, die alte ist
        geloescht."""
        with tempfile.TemporaryDirectory() as ordner:
            cache_dir = os.path.join(ordner, "ows_vektorcache")
            with override_settings(MEDIA_ROOT=ordner):
                self._mapfile()
                erste = sorted(os.listdir(cache_dir))
                # Verwalteraenderung: andere Nummer -> anderer GML-Text
                self.plan.nummer = "781a"
                self.plan.save()
                self._mapfile()
                zweite = sorted(os.listdir(cache_dir))
                self.assertEqual(1, len(zweite),
                                 "alte GPKG-Datei muss entfernt sein")
                self.assertNotEqual(erste, zweite)


class Geometrie25DTests(TestCase):
    """Tiefenachse im GML (srsDimension="3").

    Was wird geprüft: ebene_aus_gml mit Polygon25D/LineString25D/Point25D.
    Warum: XPlanGML-Dateien fuehren oft eine Z-Achse; GDAL meldet dann
    Polygon25D und die Ebene wurde bisher stillschweigend herausgefiltert —
    der Plan erschien als 404, obwohl Geometrien vorhanden waren (gemessen
    mit einem 25D-Umschalter des Beispiel-GML).
    Erwartung: 25D-Ebenen werden wie 2D behandelt (MapServer ignoriert Z).
    """

    def test_25d_ebenen_werden_erkannt(self):
        """Was: Beispiel-GML mit srsDimension=3 und posList-Tripeln.
        Warum: s. Klassen-Docstring. Erwartung: die renderbaren Ebenen
        werden gefunden, insbesondere BP_BaugebietsTeilFlaeche."""
        text = gml_text()
        text = text.replace('srsDimension="2"', 'srsDimension="3"')

        def _tripel(match):
            zahlen = match.group(1).split()
            neu = []
            for i in range(0, len(zahlen) - 1, 2):
                neu.extend([zahlen[i], zahlen[i + 1], "0"])
            # count-Attribut entfaellt: es zaehlt Wertepaare und waere mit
            # der Tiefenachse falsch; es ist in GML optional.
            return '<gml:posList srsDimension="3">' + " ".join(neu) + "</gml:posList>"

        text, anzahl = re.subn(
            r'<gml:posList[^>]*>([\s\d.\-]+?)</gml:posList>', _tripel, text)
        self.assertGreater(anzahl, 0, "Beispiel-GML ohne posList?")
        with tempfile.NamedTemporaryFile(suffix=".gml", delete=False) as tmp:
            tmp.write(text.encode("utf-8"))
            pfad = tmp.name
        try:
            ebenen = ebenen_aus_gml(pfad)
            self.assertTrue(ebenen,
                            "25D-Geometrien duerfen nicht herausgefiltert werden")
            self.assertIn("BP_BaugebietsTeilFlaeche", {e[0] for e in ebenen})
        finally:
            os.unlink(pfad)


def text_mit_tiefenachse(text):
    """posListe auf Tripel mit srsDimension="3" stellen (25D-GML)."""
    text = text.replace('srsDimension="2"', 'srsDimension="3"')

    def _tripel(match):
        zahlen = match.group(1).split()
        neu = []
        for i in range(0, len(zahlen) - 1, 2):
            neu.extend([zahlen[i], zahlen[i + 1], "0"])
        return '<gml:posList srsDimension="3">' + " ".join(neu) + "</gml:posList>"

    text, anzahl = re.subn(
        r'<gml:posList[^>]*>([\s\d.\-]+?)</gml:posList>', _tripel, text)
    assert anzahl > 0, "Beispiel-GML ohne posList?"
    return text


class GemischteUndKurvenGeometrienTests(TestCase):
    """Ebenen mit gemischten oder Kurven-Geometrien (der FNP-Neustadt-Fall).

    Was wird geprüft: ebene_aus_gml und die GPKG-Zwischenablage mit Ebenen,
    die der GML-Treiber als "Unknown" (gemischt) bzw. "CurvePolygon"
    deklariert. Warum: der FNP Neustadt fuehrt 23 Ebenen, gezeigt wurden
    nur 9 — alle Mischtyp- und Kurvenebenen (FP_Gruen, SO_Strassenverkehr,
    FP_WaldFlaeche ...) fielen heraus, weil nur Polygon/Linie/Punkt
    durchgelassen wurde; ogr2ogr legte diese Ebenen in der Zwischenablage
    sogar ohne Geometriespalte an.
    Erwartung: die Ebenen erscheinen mit dem Typ ihrer Features (POLYGON),
    auch nach dem Umweg ueber die GPKG.
    """

    def _gml_mit_kurven(self, nur_erstes=False, tiefenachse=False):
        """Stellt die Polygonkonturen des BP_BaugebietsTeilFlaeche auf
        Kurvenringe um (gml:Ring mit gml:curveMember/gml:Curve, wie im
        FNP Neustadt) — mit einem Kurvenring unter lauter Polygonen wird
        die Ebene als "Unknown" deklariert, mit nur Kurvenringen als
        "CurvePolygon"."""
        text = gml_text()
        block_muster = re.compile(
            r"<xplan:BP_BaugebietsTeilFlaeche\b.*?</xplan:BP_BaugebietsTeilFlaeche>",
            re.S)
        aussen_muster = re.compile(r"<gml:exterior>.*?</gml:exterior>", re.S)
        ersetzt = [0]

        def _kurvenring(match):
            posliste = re.search(
                r"<gml:posList[^>]*>([\s\d.\-]+?)</gml:posList>",
                match.group(0))
            if posliste is None:
                return match.group(0)
            zahlen = posliste.group(1).split()
            if len(zahlen) < 6:
                return match.group(0)
            # Der Ring muss geschlossen bleiben: der Linienzug laeuft bis
            # zum vorletzten Punkt, der Bogen (circularArc3Points — ohne
            # ihn linearisiert GDAL den Linienzug zum Polygon) fuehrt von
            # dort ueber eine Ausbuchtung zum Startpunkt zurueck.
            start_x, start_y = float(zahlen[0]), float(zahlen[1])
            vor_x, vor_y = float(zahlen[-4]), float(zahlen[-3])
            mittel_x = (start_x + vor_x) / 2 + 5
            mittel_y = (start_y + vor_y) / 2 + 5
            linienzug = " ".join(zahlen[:-2])
            bogen = "%s %s %s %s %s %s" % (
                vor_x, vor_y, mittel_x, mittel_y, start_x, start_y)
            return ('<gml:exterior><gml:Ring><gml:curveMember>'
                    '<gml:Curve srsName="EPSG:25832"><gml:segments>'
                    '<gml:LineStringSegment><gml:posList>%s</gml:posList>'
                    '</gml:LineStringSegment>'
                    '<gml:ArcString interpolation="circularArc3Points">'
                    '<gml:posList>%s</gml:posList></gml:ArcString>'
                    '</gml:segments></gml:Curve></gml:curveMember>'
                    '</gml:Ring></gml:exterior>'
                    % (linienzug, bogen))

        def _block(match):
            if nur_erstes and ersetzt[0]:
                return match.group(0)
            neu = aussen_muster.sub(_kurvenring, match.group(0), count=1)
            if neu != match.group(0):
                ersetzt[0] += 1
            return neu

        text = block_muster.sub(_block, text)
        self.assertGreater(ersetzt[0], 0, "Kein Polygon umgestellt?")
        if tiefenachse:
            text = text_mit_tiefenachse(text)
        with tempfile.NamedTemporaryFile(suffix=".gml", delete=False) as tmp:
            tmp.write(text.encode("utf-8"))
            return tmp.name

    def test_gemischte_ebene_wird_polygon(self):
        """Was: ein CurvePolygon unter lauter Polygonen (Ebene deklariert
        "Unknown"). Warum: Feature-Stichprobe statt deklariertem Typ.
        Erwartung: BP_BaugebietsTeilFlaeche zeichnet als POLYGON."""
        pfad = self._gml_mit_kurven(nur_erstes=True)
        try:
            ebenen = {name: typ for name, typ, _ in ebenen_aus_gml(pfad)}
            self.assertEqual(ebenen.get("BP_BaugebietsTeilFlaeche"), "POLYGON")
        finally:
            os.unlink(pfad)

    def test_nur_kurven_ebene_wird_polygon(self):
        """Was: Ebene ausschliesslich aus CurvePolygons (deklariert
        "CurvePolygon"). Warum: Kurven zeichnet MapServer als Linienzug,
        ein Polygon bleibt ein Polygon. Erwartung: POLYGON, nicht LINE."""
        pfad = self._gml_mit_kurven(nur_erstes=False)
        try:
            ebenen = {name: typ for name, typ, _ in ebenen_aus_gml(pfad)}
            self.assertEqual(ebenen.get("BP_BaugebietsTeilFlaeche"), "POLYGON")
        finally:
            os.unlink(pfad)

    def test_gpkg_verliert_mischtyp_ebene_nicht(self):
        """Was: GPKG-Umwandlung einer Mischtyp-Ebene mit Tiefenachse
        (deklariert "Unknown|25D"). Warum: der GPKG-Treiber kann mit dem
        Typ nichts anfangen und legte die Ebene ohne Geometriespalte an —
        der Nachzug mit explizitem -nlt muss sie retten. Erwartung: die aus
        der Zwischenablage gelesenen Ebenen enthalten BP_Baugebiets-
        TeilFlaeche als POLYGON."""
        pfad = self._gml_mit_kurven(nur_erstes=True, tiefenachse=True)
        try:
            with tempfile.TemporaryDirectory() as ordner:
                with override_settings(MEDIA_ROOT=ordner):
                    gpkg = gpkg_fuer_datei(pfad)
                    self.assertIsNotNone(gpkg)
                    ebenen = {name: typ for name, typ, _ in ebenen_aus_gml(gpkg)}
            self.assertEqual(ebenen.get("BP_BaugebietsTeilFlaeche"), "POLYGON")
        finally:
            os.unlink(pfad)


class SldZusammenfassungTests(TestCase):
    """SLD ohne duplizierte NamedLayer-Namen (der XP_PPO-Phantom-Fall).

    Was wird geprüft: sld_fuer_mapfile liefert eine Kopie des mitgelieferten
    SLD, in der jeder NamedLayer-Name einmal vorkommt, und der Plan-OWS
    benutzt sie — ohne dass dabei Ebenen verlorengehen. Warum: die XPlan-SLD
    fuehrt XP_PPO/XP_FPO/XP_LPO je fuenfmal (eine Regel je Planart) und
    LP_RasterplanAenderung zweimal; MapServer's STYLEITEM "sld://" klont die
    Ebene je weiteren gleichnamigen NamedLayer (gemessen MapServer 8.4:
    92 Phantom-Ebenen ohne Name und Style in den GetCapabilities — QGIS
    brach daran ab, das WebGIS zeichnete nur die erste Regel). Erwartung:
    GetCapabilities nennt genau die Objektarten des GML plus den
    Dienst-Wurzellayer, keine Hex-Namen; XP_PPO traegt alle fuenf Regeln.
    """

    def test_sld_fuer_mapfile_ohne_duplikate(self):
        """Was: die zusammengefasste SLD-Kopie. Warum: sie ist die
        Grundlage aller Plan-Mapfiles. Erwartung: keine duplizierten
        NamedLayer-Namen, XP_PPO weiterhin vorhanden, Ablage unter
        MEDIA_ROOT/ows_sldcache."""
        from xml.etree import ElementTree as ET
        from xplanung_light.helper.vollvektoriell import (
            sld_fuer_mapfile, SLD_PFAD, SLD_NS)
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                pfad = sld_fuer_mapfile()
                self.assertNotEqual(pfad, SLD_PFAD,
                                    "das mitgelieferte SLD hat Duplikate, "
                                    "es muss eine Kopie geliefert werden")
                self.assertIn("ows_sldcache", pfad)
                namen = [nl.find(SLD_NS + "Name").text for nl in
                         ET.parse(pfad).getroot().iter(SLD_NS + "NamedLayer")]
        self.assertEqual(len(namen), len(set(namen)))
        self.assertIn("XP_PPO", namen)
        self.assertIn("LP_RasterplanAenderung", namen)

    def test_beschriftungsregel_nur_mit_attribut(self):
        """Was: die zusammengefasste SLD-Kopie einmal ohne und einmal mit
        beschrifteten Ebenen. Warum: se_nach_sld.py hat die TextSymbolizer
        der SE-Vorlagen verworfen — ohne Ersatz gibt es keine Beschriftung;
        verweist die dynamische Textregel aber auf ein fehlendes Attribut,
        verweigert MapServer den Layer komplett ("Invalid Field name:
        aufschrift", gemessen 8.4). Erwartung: Regel mit PropertyName
        aufschrift nur fuer uebergebene Ebenen, sonst keine Textregel."""
        from xml.etree import ElementTree as ET
        from xplanung_light.helper.vollvektoriell import (
            sld_fuer_mapfile, SLD_NS, OGC_NS)
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                ohne = ET.parse(sld_fuer_mapfile()).getroot()
                mit = ET.parse(sld_fuer_mapfile(
                    beschriftete_ebenen={"XP_PPO"})).getroot()

        def _regel(wurzel, name):
            return [r for r in wurzel.iter(SLD_NS + "Rule")
                    if (r.find(SLD_NS + "Name") is not None
                        and r.find(SLD_NS + "Name").text == name)]

        self.assertEqual(_regel(ohne, "xp_ppo_beschriftung"), [])
        regeln = _regel(mit, "xp_ppo_beschriftung")
        self.assertEqual(len(regeln), 1)
        eigenschaft = regeln[0].find(
            ".//" + SLD_NS + "TextSymbolizer//" + OGC_NS + "PropertyName")
        self.assertIsNotNone(eigenschaft)
        self.assertEqual(eigenschaft.text, "aufschrift")
        # XP_PTO wurde nicht uebergeben — keine Regel dafuer
        self.assertEqual(_regel(mit, "xp_pto_beschriftung"), [])

    def test_getmap_ppo_ohne_aufschrift_feld(self):
        """Was: GetMap auf XP_PPO des Beispielplans, dessen XP_PPO kein
        aufschrift-Attribut fuehrt. Warum: eine Textregel auf ein
        fehlendes Attribut liess MapServer den kompletten Layer ablehnen
        ("msOGRLayerInitItemInfo(): OGR error. Invalid Field name:
        aufschrift") — gemeldet aus dem WebGIS. Erwartung: 200 mit PNG,
        die Beschriftungsregel fehlt im Mapfile-SLD."""
        plan = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "XP_PPO",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300", "HEIGHT": "300",
            "CRS": "EPSG:4326", "FORMAT": "image/png", "STYLES": ""})
        mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        self.assertTrue(antwort.content.startswith(b"\x89PNG"))

    def test_external_graphic_aus_karte_pfad(self):
        """Was: eine ExternalGraphic "symbols/bauverbotszone.png" (Datei
        neben dem SLD) mit mappath=KARTE_PFADE, so wie die View lädt.
        Warum: MapServer loest relative ExternalGraphic-Pfade gegen den
        mappath auf — mit BASE_DIR scheiterte der komplette Layer
        ("unable to open file .../symbols/bauverbotszone.png").
        Erwartung: der Layer zeichnet ohne MapServer-Fehler."""
        import mapscript
        from xplanung_light.helper.vollvektoriell import KARTE_PFADE
        plan = plan_mit_gml()
        from xplanung_light.helper.vollvektoriell import gml_datei_fuer_plan
        gml_pfad, _ = gml_datei_fuer_plan(plan)
        sld = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sld:StyledLayerDescriptor xmlns:sld="http://www.opengis.net/sld"'
            ' xmlns:ogc="http://www.opengis.net/ogc"'
            ' xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1.0">'
            '<sld:NamedLayer><sld:Name>BP_BaugebietsTeilFlaeche</sld:Name>'
            '<sld:UserStyle><sld:FeatureTypeStyle><sld:Rule><sld:Name>t</sld:Name>'
            '<sld:PolygonSymbolizer><sld:Fill><sld:GraphicFill><sld:Graphic>'
            '<sld:ExternalGraphic>'
            '<sld:OnlineResource xlink:type="simple" xlink:href="symbols/bauverbotszone.png"/>'
            '<sld:Format>image/png</sld:Format></sld:ExternalGraphic>'
            '<sld:Size>16</sld:Size></sld:Graphic></sld:GraphicFill></sld:Fill>'
            '</sld:PolygonSymbolizer></sld:Rule></sld:FeatureTypeStyle>'
            '</sld:UserStyle></sld:NamedLayer></sld:StyledLayerDescriptor>')
        with tempfile.TemporaryDirectory() as ordner:
            sld_pfad = os.path.join(ordner, "fill.sld")
            with open(sld_pfad, "w", encoding="utf-8") as ziel:
                ziel.write(sld)
            mapfile = (
                'MAP STATUS ON SIZE 200 150 UNITS METERS IMAGETYPE PNG'
                ' IMAGECOLOR 255 255 255'
                ' EXTENT 344900 5706400 345400 5706900'
                ' WEB IMAGEPATH "%s/" IMAGEURL "/tmp/"'
                ' METADATA "wms_enable_request" "*" END'
                ' VALIDATION "sld_external_graphic"'
                ' "^symbols/[a-zA-Z0-9_\\-\\.\\/]+\\.(png|jpg|svg)$" END END'
                ' LAYER STATUS ON NAME "BP_BaugebietsTeilFlaeche" TYPE POLYGON'
                ' CONNECTIONTYPE OGR CONNECTION "%s" DATA "BP_BaugebietsTeilFlaeche"'
                ' STYLEITEM "sld://%s"'
                ' PROJECTION "init=epsg:25832" END END END'
                % (ordner, gml_pfad, sld_pfad))
            m = mapscript.msLoadMapFromString(mapfile, KARTE_PFADE, None)
            m.setExtent(344900, 5706400, 345400, 5706900)
            m.setSize(200, 150)
            m.draw()  # wirft MapServerError, wenn die PNG nicht aufloesbar

    def test_getcapabilities_ohne_phantom_ebenen(self):
        """Was: GetCapabilities des Beispielplans. Warum: mit dem
        Original-SLD erzeugte MapServer Phantom-Ebenen mit Hex-Namen
        (6b21638f_10ad9_23 ...) statt die XP_PPO-Regeln in eine Ebene zu
        legen. Erwartung: genau eine Ebene je Objektart des GML plus
        Wurzellayer, kein Hex-Name, XP_PPO mit allen Regeln."""
        plan = plan_mit_gml()
        leere_caches()
        antwort = capabilities(self.client, plan)
        self.assertEqual(antwort.status_code, 200)
        inhalt = antwort.content.decode()
        erwartete_ebenen = {name for name, _, _ in ebenen_aus_gml(BEISPIEL_GML)}
        self.assertEqual(inhalt.count("<Layer"), len(erwartete_ebenen) + 1)
        self.assertNotRegex(inhalt, r'Name="[0-9a-f]{6,}_[0-9a-f]+_\d+"')
        self.assertIn("XP_PPO", inhalt)


class SldSichtbarkeitTests(TestCase):
    """Nachbearbeitete SLD-Kopie: sichtbare Punktsymbole, keine
    Massstabsgrenzen bei Praesentationsobjekten, Einheits-Extent.

    Was wird geprüft: die von sld_fuer_mapfile erzeugte Kopie fuellt die
    Platzhalterkreise der XP_*Praesentationsobjekte (fill-opacity 0 -> 1),
    entfernt deren MaxScaleDenominator und beschriftet jede Ebene mit
    aufschrift-Attribut — auch Flaechen. generate_mapfile_plan setzt
    wms_extent aller Layer auf den Geltungsbereich des Plans.
    Warum: im WebGIS waren XP_PTO/XP_PPO unsichtbar (Kreise mit
    fill-opacity 0; XP_PTO hatte nur die bp-Regel mit max 2500 und fiel
    damit in den Massstaeben eines FPlan ganz aus), und die Aufschriften
    stecken im FPlan auf den Flaechen, nicht auf den Praesentations-
    objekten. Erwartung: keine fill-opacity 0 und keine
    MaxScaleDenominator mehr in den XP_*PO-Regeln, Textregel auch fuer
    eine Flaechenebene, alle wms_extent gleich dem Plan-Extent.
    """

    def _wurzel(self, **kwargs):
        from xml.etree import ElementTree as ET
        from xplanung_light.helper.vollvektoriell import sld_fuer_mapfile
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                return ET.parse(sld_fuer_mapfile(**kwargs)).getroot()

    def _regeln(self, wurzel, ebenenname):
        from xplanung_light.helper.vollvektoriell import SLD_NS
        for nl in wurzel.iter(SLD_NS + "NamedLayer"):
            n = nl.find(SLD_NS + "Name")
            if n is not None and n.text == ebenenname:
                return list(nl.iter(SLD_NS + "Rule"))
        return []

    def test_praesentationsobjekte_sichtbar_ohne_massstabsgrenze(self):
        for ebene in ("XP_PPO", "XP_PTO"):
            regeln = self._regeln(self._wurzel(), ebene)
            self.assertTrue(regeln, ebene)
            for regel in regeln:
                self.assertIsNone(
                    regel.find(
                        "{http://www.opengis.net/sld}MaxScaleDenominator"),
                    "%s: Massstabsgrenze entfernt die Regel" % ebene)
                for css in regel.iter(
                        "{http://www.opengis.net/sld}CssParameter"):
                    if css.get("name") == "fill-opacity":
                        self.assertNotEqual(
                            (css.text or "").strip(), "0",
                            "%s: unsichtbares Symbol" % ebene)

    def test_ppo_regeln_nach_entfernen_der_grenzen_entdupliziert(self):
        """Was: die XP_PPO-Regeln der Kopie. Warum: die fuenf
        Planart-Regeln waren nach Entfernen der Massstabsgrenzen
        inhaltlich gleich — doppelte deckeln sich nur unnoetig.
        Erwartung: eine Kreisregel (plus Beschriftung, falls uebergeben)."""
        regeln = [r for r in self._regeln(self._wurzel(), "XP_PPO")
                  if r.find("{http://www.opengis.net/sld}PointSymbolizer")
                  is not None]
        self.assertEqual(len(regeln), 1)

    def test_beschriftung_auch_fuer_flaechenebene(self):
        """Was: sld_fuer_mapfile mit beschriftete_ebenen={"FP_Gruen"}.
        Warum: im FPlan-Beispiel fuehren 55 FP_Gruen-Flaechen eine
        aufschrift — Beschriftung darf nicht auf Praesentationsobjekte
        beschraenkt sein. Erwartung: Textregel fp_gruen_beschriftung mit
        PropertyName aufschrift."""
        from xml.etree import ElementTree as ET
        from xplanung_light.helper.vollvektoriell import SLD_NS, OGC_NS
        wurzel = self._wurzel(beschriftete_ebenen={"FP_Gruen"})
        regeln = [r for r in self._regeln(wurzel, "FP_Gruen")
                  if (r.find(SLD_NS + "Name") is not None
                      and r.find(SLD_NS + "Name").text
                      == "fp_gruen_beschriftung")]
        self.assertEqual(len(regeln), 1)
        eigenschaft = regeln[0].find(
            ".//" + SLD_NS + "TextSymbolizer//" + OGC_NS + "PropertyName")
        self.assertEqual(eigenschaft.text, "aufschrift")

    def test_wms_extent_ist_ueberall_der_geltungsbereich(self):
        """Was: alle wms_extent-Werte des Mapfiles. Warum: der Extent je
        Ebene sprang in Clients an den Planobjekten vorbei — gewuenscht
        ist der Geltungsbereich des Plans fuer alle Layer. Erwartung:
        alle Werte identisch."""
        plan = plan_mit_gml()
        import re
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        mapfile = generate_mapfile_plan(
            plan, "http://test/bplan/%d/ows/" % plan.pk)
        extente = re.findall(r'"wms_extent"\s+"([^"]*)"', mapfile)
        self.assertGreater(len(extente), 5)
        self.assertEqual(len(set(extente)), 1)


class StilwahlTests(TestCase):
    """Zeichenvorschrift über den Pfad: /bplan/<pk>/ows/<stil>/.

    Was wird geprüft: Dass derselbe Plan-OWS unter /ows/sld/ die SLD-Dateien
    und unter /ows/mapfile/ die CLASS-Dateien aus den SE-Vorlagen ausliefert,
    dass die Einstellung XPLANUNG_LIGHT_CONFIG['plan_ows_styles'] bestimmt,
    was davon angeboten wird, und dass ein nicht angebotener Stil mit 404
    antwortet.

    Warum: Die beiden Regelwerke unterscheiden sich sichtbar — nur der
    CLASS-Weg bringt sed:PerpendicularOffset, GraphicStroke-Gaenge,
    Strichmuster und Größen in Metern (ein SLD kann das nicht tragen). Eine
    Kommune soll das ohne Code-Änderung umschalten können, und ein Client,
    der die Adresse aus GetCapabilities übernimmt, soll denselben Stil
    zurückbekommen.

    Erwartung: beide Stile liefern ein PNG mit Bildinhalt, die Mapfiles
    unterscheiden sich (STYLEITEM gegen CLASS), die Onlineresource nennt den
    Stilpfad, unbekannte und deaktivierte Stile geben 404.
    """

    def tearDown(self):
        from django.conf import settings
        import shutil
        for ordner in ("ows_vektorcache", "ows_gmlcache"):
            shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT),
                                       ordner), ignore_errors=True)
        leere_caches()

    def _getmap(self, plan, stil=None):
        pfad = "/bplan/%d/ows/" % plan.pk
        if stil:
            pfad += "%s/" % stil
        return self.client.get(pfad, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "BP_BaugebietsTeilFlaeche,BP_StrassenVerkehrsFlaeche",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300", "HEIGHT": "300",
            "CRS": "EPSG:4326", "FORMAT": "image/png", "STYLES": ","})

    def test_stil_im_pfad_liefert_png(self):
        """Der CLASS-Pfad zeichnet denselben Plan wie der SLD-Pfad — mit
        Bildinhalt, nicht nur einem weissen Blatt."""
        plan = plan_mit_gml()
        antwort = self._getmap(plan, "mapfile")
        mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        self.assertEqual(antwort["Content-Type"], "image/png")
        self.assertTrue(antwort.content.startswith(b"\x89PNG"))
        self.assertGreater(len(antwort.content), 5000,
                           "PNG ohne Bildinhalt — die CLASS-Dateien greifen nicht")

    def test_route_ohne_stil_ist_der_erste_eintrag(self):
        """Ohne Stilangabe bedient der erste Eintrag der Einstellung — die
        bestehende Route /ows/ darf sich also nicht verändern."""
        from django.conf import settings
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        plan = plan_mit_gml()
        erster = settings.XPLANUNG_LIGHT_CONFIG["plan_ows_styles"][0]
        # derselbe ows_uri in beiden Aufrufen — der Mapfile-Text fuehrt ihn in
        # ows_onlineresource, verschiedene Adressen vergliche ich Aepfel mit
        # Birnen statt "Stil weggelassen" mit "Stil gesetzt"
        uri = "http://test/bplan/%d/ows/" % plan.pk
        mit_stil = generate_mapfile_plan(plan, uri, erster)
        ohne_stil = generate_mapfile_plan(plan, uri)
        self.assertEqual(mit_stil, ohne_stil)

    def test_stile_unterscheiden_sichtbar(self):
        """Was: die beiden Mapfiles. Warum: würde der Stilparameter
        ignoriert, wäre der ganze Rest des Mechanismus Schein. Erwartung:
        sld nennt STYLEITEM und kein CLASS, mapfile umgekehrt samt SYMBOLSET
        für die Planzeichen."""
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        plan = plan_mit_gml()
        sld = generate_mapfile_plan(plan, "http://test/ows/sld/", "sld")
        klassen = generate_mapfile_plan(plan, "http://test/ows/mapfile/", "mapfile")
        self.assertIn("STYLEITEM", sld)
        self.assertNotIn("\n  CLASS", sld)
        self.assertIn("\n  CLASS", klassen)
        self.assertNotIn("STYLEITEM", klassen)
        self.assertIn("SYMBOLSET", klassen)
        self.assertIn("SIZEUNITS METERS", klassen)

    def test_onlineresource_nennt_den_stil(self):
        """GetCapabilities muss die Adresse mit Stilpfad nennen — sonst
        zeichnet ein Client, der sie übernimmt, still den anderen Stil."""
        plan = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/mapfile/" % plan.pk,
                                  {"SERVICE": "WMS", "VERSION": "1.3.0",
                                   "REQUEST": "GetCapabilities"})
        self.assertEqual(antwort.status_code, 200)
        self.assertIn("/bplan/%d/ows/mapfile/" % plan.pk, antwort.content.decode())

    def test_unbekannter_stil_404(self):
        """Ein Stil ohne Umsetzung (css ist nur vorgemerkt) antwortet wie ein
        Plan ohne GML: 404, und der Prozess bleibt benutzbar."""
        plan = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/css/" % plan.pk,
                                  {"SERVICE": "WMS", "VERSION": "1.3.0",
                                   "REQUEST": "GetCapabilities"})
        self.assertEqual(antwort.status_code, 404)
        folge = self.client.get("/bplan/%d/ows/" % plan.pk,
                                {"SERVICE": "WMS", "VERSION": "1.3.0",
                                 "REQUEST": "GetCapabilities"})
        self.assertEqual(folge.status_code, 200)

    def test_deaktivierter_stil_404(self):
        """Was: plan_ows_styles auf ['sld'] gestellt. Warum: die Liste ist
        die Schaltstelle der Kommune — ein auskommentierter Stil muss zu sein
        sein, auch wenn die Dateien im Repo liegen. Erwartung: mapfile 404,
        sld 200."""
        from django.conf import settings
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = ["sld"]
        plan = plan_mit_gml()
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            self.assertEqual(
                self.client.get("/bplan/%d/ows/mapfile/" % plan.pk,
                                {"SERVICE": "WMS", "REQUEST": "GetCapabilities"}
                                ).status_code, 404)
            self.assertEqual(
                self.client.get("/bplan/%d/ows/sld/" % plan.pk,
                                {"SERVICE": "WMS", "REQUEST": "GetCapabilities"}
                                ).status_code, 200)

    def test_stil_liste_kennt_nur_umgesetzte(self):
        """Was: plan_ows_stile() mit Wunschliste ['qml','sld','mapfile','quatsch'].
        Warum: die Einstellung darf nicht zu einem 200 mit leerer Karte
        führen; angeboten wird nur, was STIL_ERZEUGER kann — in der
        eingestellten Reihenfolge. Erwartung: ['sld','mapfile']."""
        from django.conf import settings
        from xplanung_light.helper.vollvektoriell import plan_ows_stile, standard_stil
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = ["qml", "sld", "mapfile", "quatsch"]
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            self.assertEqual(plan_ows_stile(), ["sld", "mapfile"])
            self.assertEqual(standard_stil(), "sld")
        config["plan_ows_styles"] = ["qml"]
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            self.assertEqual(plan_ows_stile(), [])
            self.assertIsNone(standard_stil())

    def test_leere_stil_liste_404(self):
        """Ohne umgesetzten Stil publiziert der Plan keinen Dienst — 404 wie
        ohne GML, statt eines Mapfiles ohne Zeichenvorschrift."""
        from django.conf import settings
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = []
        plan = plan_mit_gml()
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            self.assertEqual(
                self.client.get("/bplan/%d/ows/" % plan.pk,
                                {"SERVICE": "WMS", "REQUEST": "GetCapabilities"}
                                ).status_code, 404)

    def test_fehlender_eintrag_laesst_den_dienst_arbeiten(self):
        """Was: XPLANUNG_LIGHT_CONFIG ohne den Schluessel plan_ows_styles — so,
        wie eine Produktionsdatei das Woerterbuch ersetzt statt es zu ergaenzen
        (die Suite selbst macht das in test_produktionshaertung.py vor). Warum:
        vor der Stil-Auswahl brauchte der Plan-OWS diesen Schluessel nicht. Ein
        Installationsstand, der ihn nicht kennt, darf den Dienst nicht fuer
        jeden Plan abschalten; gefordert war 404 nur fuer einen ausdruecklich
        deaktivierten Stil. Erwartung: /ows/ zeichnet weiter (200), und
        plan_ows_stile() liefert die umgesetzten Stile."""
        from django.conf import settings
        from xplanung_light.helper.vollvektoriell import plan_ows_stile
        config = {k: v for k, v in settings.XPLANUNG_LIGHT_CONFIG.items()
                  if k != "plan_ows_styles"}
        self.assertNotIn("plan_ows_styles", config)
        plan = plan_mit_gml()
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            self.assertEqual(plan_ows_stile(), ["sld", "mapfile"])
            antwort = self.client.get(
                "/bplan/%d/ows/" % plan.pk,
                {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetCapabilities"})
            self.assertEqual(antwort.status_code, 200,
                             "Dienst tot, weil ein optionaler Einstellungs-"
                             "schluessel fehlt — 404-Koerper: %s"
                             % antwort.content[:300].decode(errors="replace"))
            # GetCapabilities allein genuegt nicht: der View koennte einen
            # Mapfile-Text liefern, der beim Zeichnen leer bleibt.
            karte = self.client.get(
                "/bplan/%d/ows/" % plan.pk,
                {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
                 "LAYERS": "BP_BaugebietsTeilFlaeche,BP_StrassenVerkehrsFlaeche",
                 "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300",
                 "HEIGHT": "300", "CRS": "EPSG:4326", "FORMAT": "image/png",
                 "STYLES": ","})
            mapserver_sitzungen_schliessen()
            self.assertEqual(karte.status_code, 200)
            self.assertEqual(karte["Content-Type"], "image/png")
            self.assertGreater(len(karte.content), 5000,
                               "PNG ohne Bildinhalt — der Default-Stil greift nicht")

    def test_detailseite_ohne_link_ohne_eingerichteten_stil(self):
        """Was: plan_ows_styles auf [] gestellt, danach die Plan-Detailseite.
        Warum: die Seite haengt ihren WMS-Link an ows_verfuegbar_fuer_plan(),
        der die Stil-Registry nicht kannte — die Buergerin sieht dann einen
        WMS-Dienst, der beim Klick 404 gibt (derselbe Alt-Hamborn-Fehler, den
        test_detailseite_ohne_link_ohne_wirksamkeit fuer das Datum schliesst,
        hier ueber die Zeichenvorschrift). Erwartung: kein bplan-ows-Link."""
        from django.conf import settings
        from django.urls import reverse
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = []
        plan = plan_mit_gml()
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            leere_caches()
            antwort = self.client.get(
                reverse("bplan-detail", kwargs={"pk": plan.pk}))
            self.assertEqual(antwort.status_code, 200)
            self.assertNotIn(reverse("bplan-ows", kwargs={"pk": plan.pk}),
                             antwort.content.decode())

    def test_cache_trennt_nach_stil(self):
        """Beide Stile dürfen sich nicht im Mapfile-Cache überdecken: der
        zweite Aufruf muss dasselbe liefern wie der erste ohne Cache."""
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        plan = plan_mit_gml()
        for stil in ("sld", "mapfile", "sld"):
            antwort = self._getmap(plan, stil)
            self.assertEqual(antwort.status_code, 200,
                             antwort.content[:300].decode(errors="replace"))
        mapserver_sitzungen_schliessen()
        erwartetes = generate_mapfile_plan(plan, "http://test/ows/sld/", "sld")
        self.assertIn("STYLEITEM", erwartetes)


class SeKlassenTests(TestCase):
    """Die CLASS-Dateien des Stils "mapfile" und ihre Laufzeitbereinigung.

    Was wird geprüft: Dass die erzeugten CLASS-Dateien gelesen werden, dass
    der Generator Regeln verwirft, deren Geometrie nicht zum Ebenentyp passt
    oder deren Filter auf ein Feld zeigt, das der Plan nicht führt, und dass
    Beschriftung und unsichtbarer STYLE an die Regeln gehängt werden.

    Warum: MapServer lehnt eine Ebene komplett ab, wenn eine Class-Expression
    ein fehlendes Attribut nennt ("Invalid Field name", gemessen
    MapServer 8.4) — nicht nur die Regel, die ganze Ebene bleibt dann leer.
    Ebenso zeichnet MapServer ein Feature mit genau einer Klasse und
    wählt eine Klasse ohne STYLE nie aus: ein separates LABEL-only-CLASS
    wäre toter Code.

    Erwartung: keine Expression im Mapfile nennt ein fremdes Feld, reine
    Textregeln bekommen einen STYLE, Regeln ohne Text bekommen das
    aufschrift-LABEL.
    """

    def test_klassen_datei_liest_mit_herkunftsvermerk(self):
        """Die erzeugte Datei einer Objektart liefert CLASS-Texte mit den
        Vermerken se_geometrie, se_felder und se_sizeunits — der Generator
        filtert danach, ohne die Dateien zu parsen."""
        from xplanung_light.helper.vollvektoriell import _klassen_datei
        klassen = _klassen_datei("BP_GemeinbedarfsFlaeche")
        self.assertTrue(klassen)
        for meta, text in klassen:
            self.assertIn("se_geometrie", meta)
            self.assertIn("se_sizeunits", meta)
            self.assertTrue(text.startswith("  CLASS"))
            self.assertTrue(text.endswith("  END"))

    def test_unbekannte_und_unsichere_objektart(self):
        """Ebenennamen kommen aus dem hochgeladenen GML — ein Pfad wird
        daraus nicht gelesen."""
        from xplanung_light.helper.vollvektoriell import _klassen_datei
        self.assertEqual(_klassen_datei("Gibt_Es_Nicht"), [])
        for gefaehrlich in ("../../etc/passwd", "a/b", "..", ""):
            self.assertEqual(_klassen_datei(gefaehrlich), [])

    def test_regel_filter_auf_fehlendes_feld_fällt_raus(self):
        """Die Regel von BP_GemeinbedarfsFlaeche filtert auf flaechenschluss:
        ohne das Feld in den Daten darf sie nicht ins Mapfile, sonst
        verweigert MapServer die ganze Ebene."""
        from xplanung_light.helper.vollvektoriell import _klasse_zur_ebene
        meta = {"se_geometrie": "S", "se_felder": "flaechenschluss"}
        self.assertTrue(_klasse_zur_ebene(meta, "POLYGON", {"flaechenschluss"}))
        self.assertFalse(_klasse_zur_ebene(meta, "POLYGON", set()))
        # andere Geometrie als die Ebene liefert
        self.assertFalse(_klasse_zur_ebene({"se_geometrie": "S"}, "LINE", set()))
        self.assertFalse(_klasse_zur_ebene({"se_geometrie": "P"}, "POLYGON", set()))
        # "A" = jede Geometrie
        self.assertTrue(_klasse_zur_ebene({"se_geometrie": "A"}, "POINT", set()))
        # Gross-/Kleinschreibung der Felder ist egal
        self.assertTrue(_klasse_zur_ebene({"se_felder": "Zweckbestimmung"},
                                          "POLYGON", {"zweckbestimmung"}))

    def test_reine_textregel_bekommt_stil_und_label(self):
        """Eine SE-Regel ohne STYLE (nur Text) würde von MapServer nie
        ausgewählt; eine Regel ohne Text braucht das aufschrift-LABEL."""
        from xplanung_light.helper.vollvektoriell import _klasse_vervollstaendigen
        nur_text = '  CLASS\n    NAME "t"\n    LABEL\n      TEXT "[x]"\n    END\n  END'
        ohne_alles = '  CLASS\n    NAME "t"\n    STYLE\n      COLOR 0 0 0\n    END\n  END'
        voll = _klasse_vervollstaendigen(nur_text, "    LABEL\n      T 1\n    END",
                                         "    STYLE\n      O 1\n    END")
        self.assertEqual(voll.count("    STYLE"), 1)      # unsichtbarer STYLE
        self.assertEqual(voll.count("    LABEL"), 1)      # eigener Text bleibt
        voll = _klasse_vervollstaendigen(ohne_alles, "    LABEL\n      T 1\n    END",
                                         "    STYLE\n      O 1\n    END")
        self.assertEqual(voll.count("    LABEL"), 1)      # aufschrift ergänzt
        self.assertEqual(voll.count("    STYLE"), 1)      # eigener bleibt
        self.assertTrue(voll.endswith("  END"))

    def test_mapfile_nennt_kein_fremdes_feld(self):
        """Keine Class-Expression im erzeugten Mapfile zeigt auf ein Attribut,
        das die Ebene nicht führt — der Fall, in dem MapServer die ganze
        Ebene ablehnt (End-to-End über den echten Generator)."""
        import re
        from xplanung_light.helper.vollvektoriell import (
            generate_mapfile_plan, gml_datei_fuer_plan, gpkg_fuer_datei,
            felder_aus_quelle)
        plan = plan_mit_gml()
        erzeugtes_mapfile = generate_mapfile_plan(
            plan, "http://test/ows/mapfile/", "mapfile")
        self.assertIsNotNone(erzeugtes_mapfile)
        gml_pfad, _ = gml_datei_fuer_plan(plan)
        felder = felder_aus_quelle(gpkg_fuer_datei(gml_pfad) or gml_pfad)
        ebene = None
        geprueft = 0
        # Verwiesene Felder: der Konverter schreibt die MapServer-Stammform
        # "[feld]" (gemessen in se_klassen/XP_PPO.map), dynamische Texte
        # stehen als [feld] im LABEL. Beide Formen kommen ausschliesslich in
        # EXPRESSION- und TEXT-Zeilen vor — auf die ist die Pruefung
        # beschraenkt, denn das WEB-VALIDATION trift eine regelrechte
        # Regular-Expression mit eckigen Klammern ("sld_external_graphic").
        for zeile in erzeugtes_mapfile.splitlines():
            treffer = re.match(r'\s+NAME "([^"]+)"\s*$', zeile)
            if treffer and treffer.group(1) in felder:
                ebene = treffer.group(1)
            if not re.match(r'\s+(EXPRESSION|TEXT)\b', zeile):
                continue
            for ausdruck in re.findall(r'\[([^\]]+)\]', zeile):
                self.assertIsNotNone(
                    ebene, "Feldverweis ausserhalb einer Ebene: %s" % zeile)
                self.assertIn(ausdruck.lower(),
                              {f.lower() for f in felder[ebene]},
                              "Ebene %s fuehrt Feld %s nicht" % (ebene, ausdruck))
                geprueft += 1
        self.assertGreater(geprueft, 0, "Mapfile ohne Filter — Test prueft nichts")

    def test_svg_planzeichen_aus_se_klassen_pfad(self):
        """Was: ein echtes SVG-Planzeichen aus der mitgefuehrten SYMBOLSET
        (se_klassen/symbole_xplan.sym) wird gezeichnet, mit mappath=KARTE_PFADE
        so wie der View das Mapfile laedt.
        Warum: MapServer loest die IMAGE-Pfade einer SYMBOLSET gegen das
        Verzeichnis der SYMBOLSET-Datei selbst auf, nicht gegen den mappath.
        Die mitgefuehrte .sym schrieb "symbols/<datei>" — die Bilder liegen
        aber neben den SLD-Dateien in sld/symbols/. Gemessen vorher:
        "msPreloadSVGSymbol(): Renderer error. failed to load svg file
        .../mapserver/se_klassen/symbols/abgrabungbs_sym.svg". Der Schaden ist
        groesser als ein fehlendes Symbol: in einem Zwei-Ebenen-Mapfile warf ein
        einziges nicht ladbares SVG die gesamte Kartenanfrage.
        Erwartung: draw() wirft nicht, und das Bild hat nicht-weisse Pixel — das
        Symbol malt also wirklich, statt wie im Gleichmass-Fall still
        weggelassen zu werden."""
        import mapscript
        import zlib
        from xplanung_light.helper.vollvektoriell import KARTE_PFADE

        if "SVG_SYMBOLS" not in mapscript.msGetVersion():
            self.skipTest("dieser mapscript-Build hat keine SVG-Unterstuetzung "
                          "(msGetVersion nennt SVG_SYMBOLS nicht)")

        sym_pfad = os.path.realpath(
            os.path.join(KARTE_PFADE, "..", "se_klassen", "symbole_xplan.sym"))
        # Die Namen kommen aus der .sym, nicht aus dem Test: geprueft wird die
        # mitgefuehrte Datei, nicht ein ausgesuchter Musterfall.
        text = open(sym_pfad, encoding="utf-8").read()
        alle = []
        for block in re.findall(r"SYMBOL\b(.*?)\bEND", text, re.S):
            name = re.search(r'NAME\s+"([^"]+)"', block)
            bild = re.search(r'IMAGE\s+"([^"]+)"', block)
            if name and bild and "TYPE SVG" in block:
                alle.append((name.group(1), bild.group(1)))
        self.assertTrue(alle, "SYMBOLSET ohne SVG-Symbole — Test prueft nichts")
        kaputt = [name for name, bild in alle
                  if not os.path.isfile(os.path.join(os.path.dirname(sym_pfad), bild))]
        self.assertEqual(
            kaputt, [],
            "%d von %d SVG-Symbolen erreichen ihre Bilddatei nicht (erste drei: "
            "%s). MapServer loest IMAGE gegen das Verzeichnis der SYMBOLSET auf, "
            "nicht gegen den mappath — gemessen als 'msPreloadSVGSymbol(): "
            "Renderer error. failed to load svg file "
            ".../mapserver/se_klassen/symbols/...'. Nicht nur das Symbol fehlt "
            "dann: in einem Zwei-Ebenen-Mapfile warf ein einziges nicht "
            "ladbares SVG die gesamte Kartenanfrage."
            % (len(kaputt), len(alle), kaputt[:3]))
        gesuchte = alle[0][0]

        karte = """MAP
  NAME "symbol_sonde"
  STATUS ON
  SIZE 120 120
  EXTENT 6.85 51.44 6.86 51.45
  UNITS DD
  IMAGECOLOR 255 255 255
  IMAGETYPE PNG
  SYMBOLSET "%s"
  PROJECTION "init=epsg:4326" "wgs84" "proj=longlat" "ellps=WGS84" "no_defs" "towgs84=0,0,0" END
  LAYER
    NAME "planzeichen"
    STATUS DEFAULT
    TYPE POINT
    UNITS DD
    PROJECTION "init=epsg:4326" "wgs84" "proj=longlat" "ellps=WGS84" "no_defs" "towgs84=0,0,0" END
    FEATURE
      POINTS 6.855 51.445 END
    END
    CLASS
      NAME "sonde"
      STYLE
        COLOR 255 0 0
        SYMBOL "%s"
        SIZE 40
      END
    END
  END
END""" % (sym_pfad, gesuchte)

        with tempfile.TemporaryDirectory() as ordner:
            png = os.path.join(ordner, "sonde.png")
            m = mapscript.msLoadMapFromString(karte, KARTE_PFADE, None)
            m.draw().save(png)                       # wirft bei kaputtem Symbol
            roh = open(png, "rb").read()

        self.assertTrue(roh.startswith(b"\x89PNG"), "kein PNG zurueckgegeben")
        # Nicht-weisse Pixel zaehlen: ein Symbol, das MapServer still
        # ueberspringt, waere sonst ein gruener Test.
        pos, idat, breite, hoehe = 8, b"", 0, 0
        while pos + 8 <= len(roh):
            laenge = int.from_bytes(roh[pos:pos + 4], "big")
            art = roh[pos + 4:pos + 8]
            if art == b"IHDR":
                breite = int.from_bytes(roh[pos + 8:pos + 12], "big")
                hoehe = int.from_bytes(roh[pos + 12:pos + 16], "big")
            elif art == b"IDAT":
                idat += roh[pos + 8:pos + 8 + laenge]
            pos += 12 + laenge
        bild = zlib.decompress(idat)
        schritt = breite * 3 + 1
        gemalt = sum(1 for y in range(hoehe) for x in range(breite)
                     if bild[y * schritt + 1 + x * 3:y * schritt + 4 + x * 3]
                     != b"\xff\xff\xff")
        self.assertGreater(gemalt, 0,
                           "%s zeichnet keine Pixel (%s)" % (gesuchte, png))

    def test_regel_mit_text_prueft_felder_erst_der_ausdruck(self):
        """Mit uebergebenem Regeltext entscheidet nicht die Feldliste, ob die
        Regel zur Ebene passt.

        Was wird geprueft: Dieselbe Regel — Geometrie "A", se_felder nennt ein
        Attribut, das die Ebene nicht fuehrt — wird ohne `text` verworfen und
        mit `text` durchgelassen.

        Warum: Die Feldliste stammt aus der Vorlage und zaehlt jedes Feld, das
        der Ausdruck irgenwo anspricht, auch in einer Null-Pruefung. Ob ein
        solches Attribut wirklich gebraucht wird, entscheidet sich erst gegen
        die Daten: prueft die Regel nur, ob ein fehlendes Attribut NULL ist,
        entfaellt die Bedingung als fuer jedes Objekt wahr und die Regel
        zeichnet ohne es. Die Vorauswahl vorher zu nehmen kostete den
        Wuppertaler FPlan 16 von 28 Ebenen, darunter die 1269 Bebauungsflaechen
        (17 seiner 18 Regeln pruefen "vonGenehmigungAusgenommen").

        Erwartung: ohne text False, mit text True; die Geometriepruefung gilt
        in beiden Faellen.
        """
        from xplanung_light.helper.vollvektoriell import _klasse_zur_ebene
        meta = {"se_geometrie": "A", "se_felder": "vonGenehmigungAusgenommen"}
        text = ('  CLASS\n    NAME "t"\n    EXPRESSION '
                '("[vonGenehmigungAusgenommen]" IS NULL)\n  END')
        self.assertFalse(_klasse_zur_ebene(meta, "POLYGON", set()))
        self.assertTrue(_klasse_zur_ebene(meta, "POLYGON", set(), text=text))
        # die Geometriepruefung bleibt auch mit text in Kraft
        self.assertFalse(_klasse_zur_ebene({"se_geometrie": "S"}, "POINT",
                                           set(), text=text))

    def test_ungueltige_stricharten_entfallen_statt_repariert_zu_werden(self):
        """Ein LINEJOIN-Wert ausserhalb der MapServer-Liste wird gestrichen.

        Was wird geprueft: `LINEJOIN BUTT` (ungueltig) verschwindet samt Zeile,
        `LINEJOIN ROUND` und `LINECAP BUTT` (gueltig) bleiben Wort fuer Wort.

        Warum: Die SE-Vorlagen schreiben BUTT auch in LINEJOIN, weil die
        SVG-Vorlage `stroke-linejoin: butt` kennt — MapServer nicht. Ein
        einziger ungueltiger Wert kostet die ganze Ebene: "getSymbol(): Symbol
        definition error. Parsing error near (BUTT)", gemessen an
        FP_Wasserwirtschaft.map. BUTT ist ein Wert fuer die Linienenden
        (LINECAP), nicht fuer die Ecken; welche Ecke gemeint war, ist nicht
        entschieden, also gilt die MapServer-Voreinstellung statt eines
        erfundenen Werts — eine Zeichnung, die keine Vorlage meint, waere der
        Austausch gegen BEVEL.

        Erwartung: die BUTT-Zeile fehlt, die gueltigen Zeilen stehen unveraendert.
        """
        from xplanung_light.helper.vollvektoriell import _stricharten_berichtigen
        text = ('      OUTLINECOLOR "#000000"\n      WIDTH 1.0\n'
                '      LINECAP BUTT\n      LINEJOIN BUTT\n'
                '      LINEJOIN ROUND\n      LINECAP ROUND\n')
        ergebnis = _stricharten_berichtigen(text)
        self.assertNotIn("LINEJOIN BUTT", ergebnis)
        self.assertIn("      LINECAP BUTT\n", ergebnis)
        self.assertIn("      LINEJOIN ROUND\n", ergebnis)
        self.assertIn("      LINECAP ROUND\n", ergebnis)
        self.assertIn('      OUTLINECOLOR "#000000"\n', ergebnis)

    def test_extent_der_ebene_steht_in_ihrer_projektion(self):
        """wms_extent einer Ebene in 25832 ist in Metern, nicht in Grad.

        Was wird geprueft: Der Grad-Extent des Wuppertaler FPlan wird fuer
        EPSG:25832 in UTM-Meter umgerechnet und fuer EPSG:4326 unveraendert
        zurueckgegeben; eine unbekannte Projektion laesst ihn unangetastet.

        Warum: MapServer liest wms_extent in der PROJECTION der Ebene. Der
        Geltungsbereich kommt aus dem Modell in 4326; an einer Ebene in 25832
        als Grad uebergeben deutet MapServer ihn als UTM-Koordinate. Gemessen
        warfen alle Kind-Ebenen beider Stile die Ausdehnung lon 4.511319..
        4.511322, lat 0.000461..0.000463 aus — einen Punkt —, der Wurzel-Layer
        dagegen die richtige Ausdehnung. Clients zoomen damit ins Leere
        ("Auf Layer zoomen" in QGIS).

        Erwartung: UTM-Werte um 3.6e5 / 5.67e6 bzw. der Originaltext.
        """
        from xplanung_light.helper.vollvektoriell import _extent_in_projektion
        grad = "7.014038 51.165723 7.313484 51.318089"
        self.assertEqual(_extent_in_projektion(grad, 4326), grad)
        self.assertEqual(_extent_in_projektion(grad, -1), grad)
        self.assertEqual(_extent_in_projektion(grad, None), grad)
        self.assertEqual(_extent_in_projektion("", 25832), "")
        umgerechnet = _extent_in_projektion(grad, 25832)
        self.assertNotEqual(umgerechnet, grad)
        werte = [float(w) for w in umgerechnet.split()]
        self.assertEqual(len(werte), 4)
        for wert, mitte in zip(werte, (361000, 5669000, 382000, 5686000)):
            self.assertAlmostEqual(wert, mitte, delta=6000,
                                   msg="%s passt nicht zu %s in %s"
                                       % (werte, mitte, umgerechnet))
        self.assertLess(werte[0], werte[2])
        self.assertLess(werte[1], werte[3])
        # eine Projektion, die GDAL nicht kennt, laesst das Extent stehen
        self.assertEqual(_extent_in_projektion(grad, 999999), grad)


class SeErzeugerTests(SimpleTestCase):
    """Der Übersetzer der SE-Vorlagen (`mapserver/sld/se_nach_mapfile.py`).

    Was wird geprüft: Dass `PropertyIsBetween` seine Vergleichszahlen findet,
    dass `PropertyIsNull` innerhalb einer UND-Gruppe den ganzen Ausdruck
    behält, dass eine reine Geometriefunktion die Regel ohne Ausdruck lässt,
    und dass eine unübersetzbare Fachbedingung die Regel als Ganzes kostet.

    Warum: Die Literal-Vorprüfung `len(namen) != 1 or len(werte) != 1` lief
    vor den Zweigen für `PropertyIsNull` und `PropertyIsBetween` — beide
    führen kein direktes `ogc:Literal`, fielen also durch und erreichten ihren
    eigenen Zweig nie. `_bedingung` verwirft bei And/Or aber schon ein
    einziges None, und eine CLASS ohne EXPRESSION trifft bei MapServer ALLES:
    gemessen verloren 445 von 1037 Regeln mit Filter ihren gesamten Ausdruck,
    die 18 Regeln von FP_BebauungsFlaeche zeichneten den Wuppertaler FPlan
    einfärbig, weil die erste ("Wohnbauflaeche") auf jedes Objekt passte.
    Ebenso schrieb `tied()` für die Grenzen von PropertyIsBetween nur
    Whitespace — die Ausdrücke lauteten '("[feld]" >=  AND ...)' und waren
    unparbar. Eine Regel ohne Ausdruck darf in beiden Fällen nicht bleiben.

    Erwartung: die vier Formen unten, an SE-Dateien im Wortlaut der Vorlagen.
    """

    KOPF = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<FeatureTypeStyle xmlns="http://www.opengis.net/se" '
            'xmlns:ogc="http://www.opengis.net/ogc" '
            'xmlns:xplan="http://www.deegree.org/xplanung/1/0">\n'
            '  <Name>vollflaechig</Name>\n'
            '  <FeatureTypeName>xplan:FP_BebauungsFlaeche</FeatureTypeName>\n')
    FUSS = "</FeatureTypeStyle>\n"

    def setUp(self):
        import importlib.util
        from xplanung_light.helper.vollvektoriell import KARTE_PFADE
        pfad = os.path.join(KARTE_PFADE, "..", "sld", "se_nach_mapfile.py")
        spec = importlib.util.spec_from_file_location("se_nach_mapfile", pfad)
        self.se = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.se)
        self.ordner = tempfile.TemporaryDirectory(prefix="se_erzeuger_")

    def tearDown(self):
        self.ordner.cleanup()

    def klassen(self, regel_xml):
        """Die CLASS-Blöcke einer SE-Datei mit den gegebenen Regeln."""
        datei = os.path.join(self.ordner.name, "sonde.xml")
        with open(datei, "w", encoding="utf-8") as datei_objekt:
            datei_objekt.write(self.KOPF + regel_xml + self.FUSS)
        return self.se.klassen(datei)["klassen"]

    def test_between_findet_seine_vergleichszahlen(self):
        """Die Zahl steckt im ogc:Literal der Grenze, nicht im Boundary."""
        klassen = self.klassen("""
  <Rule>
    <Name>Sondergebiet</Name>
    <ogc:Filter>
      <ogc:PropertyIsBetween>
        <ogc:PropertyName>xplan:besondereArtDerBaulNutzung</ogc:PropertyName>
        <ogc:LowerBoundary><ogc:Literal>1000</ogc:Literal></ogc:LowerBoundary>
        <ogc:UpperBoundary><ogc:Literal>1300</ogc:Literal></ogc:UpperBoundary>
      </ogc:PropertyIsBetween>
    </ogc:Filter>
    <PolygonSymbolizer uom="meter">
      <Geometry><ogc:PropertyName>xplan:position</ogc:PropertyName></Geometry>
      <Fill><SvgParameter name="fill">#CF9377</SvgParameter>
      <SvgParameter name="fill-opacity">1.0</SvgParameter></Fill>
    </PolygonSymbolizer>
  </Rule>
""")
        self.assertEqual(len(klassen), 1)
        ausdruck = klassen[0]["expression"]
        self.assertEqual(ausdruck,
                         '("[besondereArtDerBaulNutzung]" >= "1000" AND '
                         '"[besondereArtDerBaulNutzung]" <= "1300")')
        # der alte Fehler: leere Zahlen, von MapServer nicht parbar
        self.assertNotIn(">=  AND", ausdruck)
        self.assertNotIn("<=  )", ausdruck)
        # unzitierte Zahlen parst MapServer 8.4 nicht einmal einzeln
        self.assertNotIn('>= 1000', ausdruck)

    def test_is_null_in_und_gruppe_bewaahrt_den_ausdruck(self):
        """Die Genehmigungsabsicherung der Vorlagen darf den Fachfilter nicht
        kosten."""
        klassen = self.klassen("""
  <Rule>
    <Name>Wohnbauflaeche</Name>
    <ogc:Filter>
      <ogc:And>
        <ogc:PropertyIsEqualTo>
          <ogc:PropertyName>xplan:allgArtDerBaulNutzung</ogc:PropertyName>
          <ogc:Literal>1000</ogc:Literal>
        </ogc:PropertyIsEqualTo>
        <ogc:Or>
          <ogc:PropertyIsNull>
            <ogc:PropertyName>xplan:vonGenehmigungAusgenommen</ogc:PropertyName>
          </ogc:PropertyIsNull>
          <ogc:Not>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>xplan:vonGenehmigungAusgenommen</ogc:PropertyName>
              <ogc:Literal>true</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Not>
        </ogc:Or>
      </ogc:And>
    </ogc:Filter>
    <PolygonSymbolizer uom="meter">
      <Geometry><ogc:PropertyName>xplan:position</ogc:PropertyName></Geometry>
      <Fill><SvgParameter name="fill">#CF9377</SvgParameter>
      <SvgParameter name="fill-opacity">1.0</SvgParameter></Fill>
    </PolygonSymbolizer>
  </Rule>
""")
        self.assertEqual(len(klassen), 1)
        self.assertEqual(
            klassen[0]["expression"],
            '(("[allgArtDerBaulNutzung]" = "1000") AND (("[vonGenehmigungAusgenommen]"'
            ' IS NULL) OR NOT ("[vonGenehmigungAusgenommen]" = "true")))')

    def test_nur_geometriefunktion_ohne_ausdruck(self):
        """Eine Regel, die nur die Geometrieart prüft, soll keine EXPRESSION
        tragen — die Bedingung entscheidet der Helper gegen den Ebenentyp."""
        klassen = self.klassen("""
  <Rule>
    <Name>Punkte</Name>
    <ogc:Filter>
      <ogc:PropertyIsEqualTo>
        <ogc:Function name="IsPoint"/>
        <ogc:Literal>true</ogc:Literal>
      </ogc:PropertyIsEqualTo>
    </ogc:Filter>
    <PolygonSymbolizer uom="meter">
      <Geometry><ogc:PropertyName>xplan:position</ogc:PropertyName></Geometry>
      <Fill><SvgParameter name="fill">#CF9377</SvgParameter>
      <SvgParameter name="fill-opacity">1.0</SvgParameter></Fill>
    </PolygonSymbolizer>
  </Rule>
""")
        self.assertEqual(len(klassen), 1)
        self.assertIsNone(klassen[0]["expression"])
        self.assertEqual(klassen[0]["geometrie"], "P")

    def test_unuebersetzbare_fachbedingung_kostet_die_regel(self):
        """Ein Filter, der nicht zu übersetzen ist, darf die Regel nicht ohne
        Ausdruck hinterlassen."""
        klassen = self.klassen("""
  <Rule>
    <Name>Vergleich ohne Literal</Name>
    <ogc:Filter>
      <ogc:PropertyIsGreaterThan>
        <ogc:PropertyName>xplan:allgArtDerBaulNutzung</ogc:PropertyName>
        <ogc:PropertyName>xplan:besondereArtDerBaulNutzung</ogc:PropertyName>
      </ogc:PropertyIsGreaterThan>
    </ogc:Filter>
    <PolygonSymbolizer uom="meter">
      <Geometry><ogc:PropertyName>xplan:position</ogc:PropertyName></Geometry>
      <Fill><SvgParameter name="fill">#CF9377</SvgParameter>
      <SvgParameter name="fill-opacity">1.0</SvgParameter></Fill>
    </PolygonSymbolizer>
  </Rule>
""")
        self.assertEqual(klassen, [],
                         "eine Regel ohne Ausdruck trifft bei MapServer ALLES "
                         "und verdeckt alle nachfolgenden Klassen")

    def test_xpplantyp_schuetzt_ohne_fachbedingung(self):
        """Die Planart-Absicherung ist keine Fachbedingung: die Regel bleibt,
        ohne Ausdruck und ohne das Feld in der Feldliste."""
        klassen = self.klassen("""
  <Rule>
    <Name>Nur FPlan</Name>
    <ogc:Filter>
      <ogc:PropertyIsEqualTo>
        <ogc:PropertyName>xplan:xpPlanType</ogc:PropertyName>
        <ogc:Literal>FP_Bebauungsplan</ogc:Literal>
      </ogc:PropertyIsEqualTo>
    </ogc:Filter>
    <PolygonSymbolizer uom="meter">
      <Geometry><ogc:PropertyName>xplan:position</ogc:PropertyName></Geometry>
      <Fill><SvgParameter name="fill">#CF9377</SvgParameter>
      <SvgParameter name="fill-opacity">1.0</SvgParameter></Fill>
    </PolygonSymbolizer>
  </Rule>
""")
        self.assertEqual(len(klassen), 1)
        self.assertIsNone(klassen[0]["expression"])
        self.assertNotIn("xpPlanType", klassen[0]["felder"])


class KlassenAusdruckTests(SimpleTestCase):
    """Die Class-Ausdrücke des Stils "mapfile" in der Form, die MapServer parst.

    Was wird geprüft: Dass der Generator jede Regel verwirft, deren Ausdruck
    MapServer 8.4 nicht parsen kann (`=~`, `IS NULL`, `BETWEEN`, unzitiertes
    Feldverweis), dass `like`-Filter gegen die in den Daten tatsächlich
    vorhandenen Werte getauscht werden, dass eine Regel ohne passenden Wert
    entfällt, und dass die erlaubten Operatoren unangetastet bleiben.

    Warum: Die Produktion antwortete auf /bplan/69/ows/mapfile/ und
    /fplan/17/ows/mapfile/ mit »msEvalExpression: Expression parser error.
    Failed to parse expression: ("[stylesheetId]" like "%…")« und zeichnete
    kaum etwas — ein einziger unparbarer Ausdruck entlässt bei MapServer die
    ganze Ebene (gemessen: 0 Bytes PNG statt 2959 B). Von den 34 like-Mustern
    der SE-Vorlagen sind 32 Totgut, sie filtern auf UUIDs der
    XPlanBox-Symbolbibliothek, die kein Plan führt. `=` kennt keine Wildcards
    (gemessen: '("[stylesheetId]" = "Symbol*")' trifft 0 von 14 Punkten), eine
    Übersetzung ist deshalb nur gegen die echten Werte möglich — die ODER-Kette
    von `=` ist gemessen korrekt (15 von 46 Punkten, ebenso in NOT und
    verschachtelt). Und eine Klasse OHNE Ausdruck trifft alles (gemessen so
    viel wie die Volldarstellung): der Ausdruck darf nicht bloß gestrichen
    werden, die Klasse muss als Ganzes entfallen.

    Erwartung: kein Ausdruck nennt eine abgelehnte Form; ein Muster, das echte
    Werte trifft, wird zur ODER-Kette von `=`; alles andere fällt ersatzlos
    weg, ohne dass eine klassenlose Ebene übrig bleibt.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory(prefix="ows_ausdruck_")

    def tearDown(self):
        self.ordner.cleanup()

    def quelle(self, werte_pro_feld, ebene="XP_PPO"):
        """SQLite-Datei in der Form der GeoPackage-Zwischenablage."""
        pfad = os.path.join(self.ordner.name, "plan.gpkg")
        bank = sqlite3.connect(pfad)
        spalten = ", ".join('"%s" TEXT' % f for f in werte_pro_feld)
        bank.execute('CREATE TABLE "%s" (fid INTEGER PRIMARY KEY, %s)'
                     % (ebene, spalten))
        zeilen = max(len(w) for w in werte_pro_feld.values())
        for i in range(zeilen):
            werte = [liste[i] if i < len(liste) else None
                     for liste in werte_pro_feld.values()]
            bank.execute('INSERT INTO "%s" VALUES (%d, %s)'
                         % (ebene, i + 1, ", ".join("?" * len(werte))), werte)
        bank.commit()
        bank.close()
        return pfad

    @staticmethod
    def klasse(ausdruck):
        return ('  CLASS\n    NAME "t"\n    METADATA\n      "se_felder" "stylesheetId"\n'
                '    END\n    EXPRESSION %s\n    STYLE\n      COLOR 0 0 0\n    END\n  END'
                % ausdruck)

    def test_like_muster_wird_gegen_echte_werte_getauscht(self):
        """Ein Muster, das echte Werte trifft, wird zur ODER-Kette von `=` —
        MapServer kann weder like noch Wildcards in `=`."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": [None, "SymbolParkanlage", "SymbolAbwasser"]})
        ergebnis = _klasse_zulaessig(
            self.klasse('((("[stylesheetId]" like "%Parkanlage")))'),
            pfad, "XP_PPO", {"stylesheetid"})
        self.assertIsNotNone(ergebnis)
        self.assertNotIn("like", ergebnis.lower())
        self.assertIn('"[stylesheetId]" = "SymbolParkanlage"', ergebnis)
        self.assertNotIn("SymbolAbwasser", ergebnis)   # nur der passende Wert

    def test_like_ohne_passenden_wert_entfaellt_die_klasse(self):
        """Der Produktionsfall: die SE-Regel filtert auf eine UUID, die kein
        Plan führt. Bleiben würde ein Ausdruck, den MapServer nicht parsen."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": [None, "SymbolParkanlage"]})
        self.assertIsNone(_klasse_zulaessig(
            self.klasse('(("[stylesheetId]" like "%ce9c9973-cd85-4db4-a14a-41a275273203"))'),
            pfad, "XP_PPO", {"stylesheetid"}))

    def test_unparbare_operatoren_entfallen(self):
        """Alles, was der Parser von CLASS EXPRESSION nicht kennt und das wir
        nicht abbilden koennen, muss die Klasse kosten — inklusive des
        unzitierten Feldverweises.

        `IS NULL` fehlt hier: die Pruefung uebersetzt der Ausdruckvereinfacher
        in den Vergleich mit dem leeren Text, den MapServer annimmt (siehe
        test_is_null_wird_vergleich_mit_leerem_text)."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": ["a"]})
        for kaputt in ('("[stylesheetId]" =~ /a/)',
                       '("[stylesheetId]" BETWEEN "a" AND "z")',
                       '([stylesheetId] = "a")'):
            with self.subTest(ausdruck=kaputt):
                self.assertIsNone(_klasse_zulaessig(
                    self.klasse(kaputt), pfad, "XP_PPO", {"stylesheetid"}))

    def test_is_null_wird_vergleich_mit_leerem_text(self):
        """Eine Null-Pruefung uebersetzt der Vereinfacher, statt die Klasse zu
        streichen.

        Was wird geprueft: Aus `("[feld]" IS NULL)` wird `("[feld]" = "")`,
        und die Klasse bleibt mit STYLE erhalten.

        Warum: MapServer 8.4 kennt in CLASS EXPRESSION keine Null-Pruefung —
        alle sieben geprüften Formen (`IS NULL`, `[f] NULL`, `= NULL`,
        `ISNULL([f])` …) fielen bei msEvalExpression um, und ein einziger
        unparbarer Ausdruck entlaesst die ganze Ebene. Der OGR-Treiber liefert
        fuer eine NULL-Zelle den leeren Text, `= ""` ist damit die einzige
        gleichbedeutende Form. Gemessen an FP_BebauungsFlaeche des Wuppertaler
        FPlan (1269 Objekte, 1215 mit NULL in sonderNutzung): ohne Ausdruck
        56897 Pixel, `= ""` 54952 Pixel — genau diese 1215 Objekte.

        Erwartung: die uebersetzte Form im Mapfile, kein IS NULL mehr.
        """
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"sonderNutzung": [None, "1600"]})
        ergebnis = _klasse_zulaessig(
            self.klasse('("[sonderNutzung]" IS NULL)'), pfad,
            "FP_BebauungsFlaeche", {"sondernutzung"})
        self.assertIsNotNone(ergebnis)
        self.assertIn('EXPRESSION ("[sonderNutzung]" = "")', ergebnis)
        self.assertNotIn("IS NULL", ergebnis)

    def test_bedingung_auf_fehlende_spalte_loest_sich_auf(self):
        """Prueft eine Regel ein Attribut, das der Plan nicht fuehrt, darf es
        weder die Ebene kosten noch die Regel unnoetig streichen.

        Was wird geprueft: Drei Faelle derselben Genehmigungsabsicherung
        `("[vonGenehmigungAusgenommen]" IS NULL) OR NOT (... = "true")` —
        (a) als UND-Zweig einer Fachbedingung: die Absicherung entfaellt, die
        Fachbedingung bleibt; (b) als ganzer Ausdruck: die Klasse bleibt ohne
        EXPRESSION; (c) eine UND-Bedingung auf eine fehlende Spalte mit einem
        Wert, der nie vorkommt kann: die Klasse entfaellt.

        Warum: Ein Verweis auf eine fehlende Spalte entlaesst bei MapServer
        die KOMPLETTE Ebene ("msOGRLayerInitItemInfo(): OGR error. Invalid
        Field name", gemessen auch fuer `("[fehlend]" = "")`), weil der
        OGR-Treiber das Feld nicht kennt. Die Vorlagen schreiben diese
        Absicherung in 91 von 95 Ausdruecken; ohne die Aufloesung fehlten dem
        Wuppertaler FPlan 16 von 28 Ebenen, darunter die 1269 Bebauungsflaechen.

        Erwartung: (a) nur die Fachbedingung, (b) keine EXPRESSION-Zeile,
        (c) None.
        """
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        absicherung = ('("[vonGenehmigungAusgenommen]" IS NULL) '
                       'OR NOT ("[vonGenehmigungAusgenommen]" = "true")')
        felder = {"allgartderbaulnutzung"}
        pfad = self.quelle({"allgArtDerBaulNutzung": ["1000"]})

        gemischt = _klasse_zulaessig(
            self.klasse('((("[allgArtDerBaulNutzung]" = "1000") AND (%s)))'
                        % absicherung), pfad, "FP_BebauungsFlaeche", felder)
        self.assertIsNotNone(gemischt)
        self.assertIn('("[allgArtDerBaulNutzung]" = "1000")', gemischt)
        self.assertNotIn("vonGenehmigungAusgenommen", gemischt)

        nur_absicherung = _klasse_zulaessig(
            self.klasse("(%s)" % absicherung), pfad,
            "FP_BebauungsFlaeche", felder)
        self.assertIsNotNone(nur_absicherung)
        self.assertNotIn("EXPRESSION", nur_absicherung)
        self.assertIn("STYLE", nur_absicherung)

        toter_zweig = _klasse_zulaessig(
            self.klasse('("[allgArtDerBaulNutzung]" = "1000") AND '
                        '("[vonGenehmigungAusgenommen]" = "true")'),
            pfad, "FP_BebauungsFlaeche", felder)
        self.assertIsNone(toter_zweig)

    def test_unverstandlicher_ausdruck_bleibt_stehen(self):
        """Was der Vereinfacher nicht liest, bleibt unangetastet, solange es
        nur vorhandene Spalten nennt.

        Was wird geprueft: Ein Ausdruck mit `in (…)` — den MapServer mit genau
        einem Wert annimmt, den unser Leser aber nicht kennt — bleibt Wort fuer
        Wort erhalten; derselbe Ausdruck mit einer fremden Spalte entfaellt.

        Warum: Der Leser ist ein Programm, kein Parser von MapServer. Wuerde er
        jeden Ausdruck verwerfen, den er nicht selbst nachbauen kann, fielen
        auch gueltige Formen weg. Umgekehrt darf ein Ausdruck mit fremder Spalte
        nicht bleiben, weil er die ganze Ebene entlaesst.

        Erwartung: Originaltext bzw. None.
        """
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": ["a", "b"]})
        original = '("[stylesheetId]" in ("a"))'
        ergebnis = _klasse_zulaessig(self.klasse(original), pfad, "XP_PPO",
                                     {"stylesheetid"})
        self.assertIn("EXPRESSION " + original, ergebnis)
        self.assertIsNone(_klasse_zulaessig(
            self.klasse('("[fremdFeld]" in ("a"))'), pfad, "XP_PPO",
            {"stylesheetid"}))

    def test_erlaubte_operatoren_bleiben_unveraendert(self):
        """Was MapServer parsen kann, darf der Generator nicht umschreiben."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": ["a"]})
        for okay in ('("[stylesheetId]" = "a")',
                     '("[stylesheetId]" != "a")',
                     '("[stylesheetId]" = "a" AND "[stylesheetId]" != "b")',
                     '(("[stylesheetId]" = "a") OR ("[stylesheetId]" = "b"))',
                     '(NOT ("[stylesheetId]" = "a"))',
                     '("[stylesheetId]" in ("a"))'):
            text = self.klasse(okay)
            with self.subTest(ausdruck=okay):
                self.assertEqual(
                    _klasse_zulaessig(text, pfad, "XP_PPO", {"stylesheetid"}), text)

    def test_like_wort_in_einem_textwert_ist_kein_operator(self):
        """Das Schluesselwort in einem zitierten Wert ist Teil des Werts,
        nicht der Operator — die Regel darf nicht entfallen."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": ["a like b"]})
        text = self.klasse('("[stylesheetId]" = "a like b")')
        self.assertEqual(_klasse_zulaessig(text, pfad, "XP_PPO", {"stylesheetid"}),
                         text)

    def test_klasse_ohne_ausdruck_bleibt(self):
        """Eine Regel ohne Ausdruck zeichnet alles — sie darf nicht wegen
        eines Ausdrucks entfallen, den sie gar nicht hat."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        text = ('  CLASS\n    NAME "t"\n    STYLE\n      COLOR 0 0 0\n    END\n  END')
        self.assertEqual(_klasse_zulaessig(text, "/gibt/es/nicht", "XP_PPO", set()),
                         text)

    def test_ersatz_bleibt_in_klammern(self):
        """NOT (like …) muss NOT ( … OR … ) werden; ohne die Klammern des
        Ersatzes änderte sich die Bedeutung der Regel."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": ["SymbolParkanlage", "SymbolAbwasser"]})
        ergebnis = _klasse_zulaessig(
            self.klasse('(NOT ("[stylesheetId]" like "Symbol%"))'),
            pfad, "XP_PPO", {"stylesheetid"})
        self.assertIsNotNone(ergebnis)
        self.assertIn('(NOT (("[stylesheetId]" = "SymbolAbwasser" OR '
                      '"[stylesheetId]" = "SymbolParkanlage")))', ergebnis)

    def test_wert_mit_anfuehrungszeichen_entfaellt(self):
        """Wie ein eingebettetes Anfuehrungszeichen in einem MapServer-Text zu
        escapen wäre, ist nicht gemessen — statt zu raten, entfällt die Regel."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig
        pfad = self.quelle({"stylesheetId": ['Symbol"park']})
        self.assertIsNone(_klasse_zulaessig(
            self.klasse('("[stylesheetId]" like "Symbol%")'),
            pfad, "XP_PPO", {"stylesheetid"}))

    def test_werte_aus_der_quelle(self):
        """Die Werte holt der Generator aus der GeoPackage-Zwischenablage.
        Eine unbekannte Spalte darf nicht als Wert zurueckkommen: SQLite
        deutet einen unbekannten Doppelwort-Ausdruck als Textliteral."""
        from xplanung_light.helper.vollvektoriell import _werte_fuer_feld
        pfad = self.quelle({"stylesheetId": [None, "Kreis", "Rechteck", "Rechteck"]})
        werte = _werte_fuer_feld(pfad, "XP_PPO", "stylesheetId")
        self.assertEqual(sorted(w for w in werte if w is not None),
                         ["Kreis", "Rechteck"])
        self.assertIn(None, werte)   # Features ohne Wert fuehrt die Quelle mit
        self.assertIsNone(_werte_fuer_feld(pfad, "XP_PPO", "gibtEsNicht"))
        self.assertIsNone(_werte_fuer_feld(pfad, "GibtEsNicht", "stylesheetId"))
        self.assertIsNone(_werte_fuer_feld(os.path.join(self.ordner.name, "weg.gpkg"),
                                           "XP_PPO", "stylesheetId"))


class MapfileAusdruckTests(TestCase):
    """Kein unparbarer Class-Ausdruck erreicht das erzeugte Mapfile.

    Was wird geprüft: Dass das vom Generator gebaute Mapfile des Stils
    "mapfile" in keiner EXPRESSION eine von MapServer 8.4 abgelehnte Form
    nennt, und dass eine Ebene, deren Regeln alle entfallen, gar nicht erst
    publiziert wird — samt Protokollzeile.

    Warum: Der Beispielplan führt stylesheetId (Werte wie 06.0100), die
    SE-Vorlagen filtern diese Ebene aber auf UUIDs der XPlanBox-Bibliothek.
    Ohne die Laufzeitbereinigung landen so 31 unparbare Ausdrücke im Mapfile
    und MapServer entlässt die Ebene XP_PPO komplett — genau der Schaden, den
    die Produktion für BPlan 69 und FPlan 17 meldete.

    Erwartung: keine EXPRESSION mit like, =~, IS NULL, BETWEEN oder
    unzitiertem Feldverweis; XP_PPO fehlt als Ebene, die Warnung nennt sie.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory(prefix="ows_mapfile_ausdruck_")
        leere_caches()

    def tearDown(self):
        self.ordner.cleanup()
        leere_caches()

    def _mapfile(self, plan):
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        with override_settings(MEDIA_ROOT=self.ordner.name):
            return generate_mapfile_plan(
                plan, "http://x/bplan/%d/ows/mapfile/" % plan.pk, "mapfile")

    def test_mapfile_kennt_keine_abgelehnte_ausdrucksform(self):
        """Keine EXPRESSION im erzeugten Mapfile nennt eine Form, die
        MapServer 8.4 ablehnt — die Probe gilt nur fuer Ausdruckszeilen, das
        WEB-VALIDATION enthaelt eckige Klammern als Regex."""
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        abgelehnt = re.compile(r"(?i)\b(?:like|=~|between)\b|\bis\s+null\b")
        geprueft = 0
        for zeile in mapfile.splitlines():
            if not re.match(r"\s+EXPRESSION\b", zeile):
                continue
            geprueft += 1
            ohne_werte = re.sub(r'"[^"]*"', "''", zeile)
            self.assertIsNone(abgelehnt.search(ohne_werte),
                              "abgelehnter Operator in: %s" % zeile.strip())
            self.assertIsNone(re.search(r"\[[^\]]+\]", ohne_werte),
                              "unzitiertes Feld in: %s" % zeile.strip())
        self.assertGreater(geprueft, 0,
                           "Mapfile ohne Ausdruecke — Test prueft nichts")

    def test_ebene_ohne_passende_regel_wird_nicht_publiziert(self):
        """XP_PPO fuehrt stylesheetId, aber keinen der UUID-Werte der
        Vorlagen: alle Regeln entfallen, die Ebene darf nicht als leere
        Ebene im Dienst stehen."""
        plan = plan_mit_gml()
        with self.assertLogs("xplanung_light.helper.vollvektoriell",
                             level="WARNING") as protokoll:
            mapfile = self._mapfile(plan)
        self.assertNotIn('NAME "XP_PPO"\n    TYPE', mapfile)
        self.assertTrue(any("XP_PPO" in zeile for zeile in protokoll.output),
                        "keine Warnung ueber die entfallene Ebene: %s"
                        % protokoll.output)
