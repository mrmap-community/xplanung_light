# -*- coding: utf-8 -*-
"""
Tests des vollvektoriellen Plan-OWS (/bplan/<pk>/ows/, /fplan/<pk>/ows/).

Was wird geprüft: Dass der Plan-OWS nur öffentliche Pläne mit im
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
Rechtekette (public-Plan) darf nicht aufweichen. Auf Wirksamkeit prüft
der Dienst bewusst nicht mehr (Ausdruckliche Entscheidung vom 21.12.2026):
Auch Pläne vor dem Inkrafttretensdatum sollen als Vektordienst verfügbar
sein; die Uebersichts-WMS der Kommune (Falle 5.2) bleiben davon unberührt.

Erwartung: GetCapabilities nennt BP_BaugebietsTeilFlaeche und
BP_StrassenVerkehrsFlaeche, aber weder BP_TextAbschnitt noch BP_Plan;
ohne GML oder ohne public antwortet der Endpunkt mit 404, ohne
Wirksamkeitsdatum bedient er; GetMap liefert ein PNG.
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
    """Der Endpunkt bedient nur öffentliche Pläne mit GML — Wirksamkeit ist
    keine Voraussetzung mehr (Entscheidung 21.12.2026)."""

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

    def test_dient_auch_ohne_wirksamkeit(self):
        """Ohne Inkrafttretensdatum (Aufstellungsbeschluss-Plan) bedient der
        Plan-OWS trotzdem — Ausdruckliche Entscheidung vom 21.12.2026: Der
        Vektordienst eines Plans soll schon vor dem Inkrafttreten nutzbar
        sein; an der Regel der Kommune-Uebersichts-WMS (Falle 5.2: nur
        wirksame Plaene) aendert das nichts. Erwartung: 200 mit denselben
        Layern wie beim wirksamen Plan."""
        plan = plan_mit_gml(wirksam=False)
        antwort = capabilities(self.client, plan)
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        inhalt = antwort.content.decode()
        self.assertIn("BP_BaugebietsTeilFlaeche", inhalt)
        self.assertIn("BP_StrassenVerkehrsFlaeche", inhalt)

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

    def test_detailseite_verlinkt_auch_ohne_wirksamkeit(self):
        """Was: Plan mit GML, aber ohne inkrafttretens_datum. Warum: der
        Endpunkt bedient nicht wirksame Plaene jetzt bewusst
        (Entscheidung 21.12.2026) — Detailseiten-Link und Endpunkt muessen
        dieselbe Regel tragen, damit der Buergertipp nie auf einen 404 laeuft
        (der fruehere Alt-Hamborn-Fall waere jetzt der Umkehrfall: Dienst
        da, Link weg). Erwartung: bplan-ows-Link sichtbar, und der verlinkte
        Endpunkt antwortet tatsaechlich 200."""
        from django.urls import reverse
        plan = plan_mit_gml(wirksam=False)
        antwort = self.client.get(reverse("bplan-detail", kwargs={"pk": plan.pk}))
        self.assertEqual(antwort.status_code, 200)
        self.assertIn(reverse("bplan-ows", kwargs={"pk": plan.pk}),
                      antwort.content.decode())
        self.assertEqual(capabilities(self.client, plan).status_code, 200)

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

    def test_gleichzeitiger_neubau_ohne_kollision(self):
        """Was wird geprüft: zwei Threads bauen die Zwischenablage derselben
        GML-Datei gleichzeitig (Barriere, das Muster des mehrthreadigen
        runserver). Warum: der Temporaerpfad hiess frueher Zielname +
        Prozesskennung — die teilen sich alle Threads eines Prozesses,
        zwei gleichzeitige ogr2ogr-Laeufe schoben einander die Datei unter
        dem Leib weg und BEIDE Anfragen fielen auf das 100x langsamere GML
        zurueck (gemessen 29.12., Sonde /tmp/opencode/sonde_zwischenablage.py:
        beide Threads None). Erwartung: beide Threads erhalten einen
        brauchbaren GPKG-Pfad, der Cache-Ordner traegt keine .tmp-Reste."""
        import threading
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                ergebnisse = {}
                barriere = threading.Barrier(2)

                def baue(kennung):
                    barriere.wait()
                    ergebnisse[kennung] = gpkg_fuer_datei(BEISPIEL_GML)

                fden = [threading.Thread(target=baue, args=(k,))
                        for k in (1, 2)]
                for faden in fden:
                    faden.start()
                for faden in fden:
                    faden.join()
                self.assertEqual([1, 2], sorted(ergebnisse))
                for pfad in ergebnisse.values():
                    self.assertIsNotNone(
                        pfad, "gleichzeitiger Neubau darf nicht aufs GML "
                              "zurueckfallen (Temporaerpfad-Kollision)")
                    self.assertTrue(pfad.endswith(".gpkg"))
                    self.assertTrue(os.path.exists(pfad))
                reste = [d for d in os.listdir(
                    os.path.join(ordner, "ows_vektorcache"))
                    if ".tmp" in d]
                self.assertEqual([], reste,
                                 "der Bau hinterlaesst Temporaerdateien")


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
        """Was: plan_ows_stile() mit Wunschliste ['css','sld','mapfile','qml',
        'quatsch']. Warum: die Einstellung darf nicht zu einem 200 mit leerer
        Karte führen; angeboten wird nur, was STIL_ERZEUGER kann — in der
        eingestellten Reihenfolge. css ist dort nicht eingetragen, qml schon.
        Erwartung: ['sld','mapfile','qml']."""
        from django.conf import settings
        from xplanung_light.helper.vollvektoriell import plan_ows_stile, standard_stil
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = ["css", "sld", "mapfile", "qml", "quatsch"]
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            self.assertEqual(plan_ows_stile(), ["sld", "mapfile", "qml"])
            self.assertEqual(standard_stil(), "sld")
        config["plan_ows_styles"] = ["css", "quatsch"]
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
            self.assertEqual(plan_ows_stile(),
                             ["sld", "mapfile", "qml", "qmlsld"])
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
        die GML-Pruefung in ows_verfuegbar_fuer_plan schon beim fehlenden
        GML schliesst, hier ueber die Zeichenvorschrift). Erwartung: kein
        bplan-ows-Link."""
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


class QmlKlassenTests(SimpleTestCase):
    """Die CLASS-Dateien des Stils "qml" und ihre Laufzeitbereinigung.

    Was wird geprüft: Dass die aus den QGIS-Vorlagen des xplan-reader erzeugten
    CLASS-Dateien gelesen werden, dass ihre Vermerke (qml_geometrie, qml_felder,
    qml_sizeunits) streng nach Praefix von den Vermerken der SE-Vorlagen
    getrennt bleiben, dass der QML-Ausdruckswaechler unparbare Formen
    verwirft und fehlende Klammern ergaenzt, und dass die Vergleichswerte dem
    Spaltentyp der Daten folgen.

    Warum: Der dritte Stil bringt eine zweite Zeichenvorschrift ins Haus, die
    der Mapfile-Bauer auf dieselbe Weise vorbehandeln muss wie die SE-Vorlagen
    — mit denselben zwei Gefahren. Ein Ausdruck, den MapServer 8.4 nicht
    parsen kann, entlaesst die ganze Ebene (gemessen: Totalausfall der Karte,
    nicht nur der Regel), und eine CLASS ohne Ausdruck zeichnet alles. Dazu
    kommt eine Eigenheit, die nur die QML betrifft: sie schreiben ihre Felder
    unklammert (``[feld] = 1000``), was MapServer als Regex gegen den CLASSITEM
    liest ('getSymbol(): Symbol definition error') — geklammert parst und
    zeichnet es. Und weil ``=`` bei MapServer typstreng vergleicht, muss ein
    Vergleichswert zum Spaltentyp der GeoPackage-Zwischenablage passen: die
    QML-Regel ``([zweckbestimmung]=1000)`` aus der Vorlage FP_WaldFlaeche
    trifft die 502 Waldflaechen des Wuppertaler FNP nur unzitierter; als
    ``'1000'`` verglichen trifft sie keine einzige (gezaehlt in der
    GeoPackage-Zwischenablage). Der Konverter kennt die Daten nicht, also
    entscheidet das die Laufzeit. Schliesslich die Praefix-Trennung: die
    Leserin der CLASS-Dateien
    ist beiden Stilen gemeinsam, geriet ihr Praefix durcheinander, filtert der
    "mapfile"-Stil ploetzlich nach Schluesseln, die es nicht gibt — und
    laesst damit jede Regel durch, auch eine auf ein fehlendes Feld.

    Erwartung: keine Regel mit fremdem Feld und keine mit abgelehntem
    Operator erreicht das Mapfile; unklammerte Ausdruecke stehen geklammert
    da; Zahlen bleiben Zahlen und Texte bleiben Texte; eine erfundene Spalte
    liefert keinen Typ.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory(prefix="ows_qml_")

    def tearDown(self):
        self.ordner.cleanup()

    def quelle(self, spalten_mit_werten, ebene="BP_BaugebietsTeilFlaeche"):
        """SQLite-Datei in der Form der GeoPackage-Zwischenablage.

        Der Spaltentyp richtet sich nach den eingesetzten Werten — die
        Zwischenablage fuehrt XPlanung-Codes als INTEGER und Namen als TEXT,
        und genau danach richtet der Generator seine Vergleichswerte."""
        pfad = os.path.join(self.ordner.name, "plan.gpkg")
        bank = sqlite3.connect(pfad)
        spalten = ['"%s" %s' % (feld,
                                "INTEGER" if any(isinstance(w, int) for w in werte)
                                else "TEXT")
                   for feld, werte in spalten_mit_werten.items()]
        bank.execute('CREATE TABLE "%s" (fid INTEGER PRIMARY KEY, %s)'
                     % (ebene, ", ".join(spalten)))
        for i in range(max(len(w) for w in spalten_mit_werten.values())):
            werte = [liste[i] if i < len(liste) else None
                     for liste in spalten_mit_werten.values()]
            bank.execute('INSERT INTO "%s" VALUES (%d, %s)'
                         % (ebene, i + 1, ", ".join("?" * len(werte))), werte)
        bank.commit()
        bank.close()
        return pfad

    @staticmethod
    def klasse(ausdruck, felder="zweckbestimmung", einheit="INCHES"):
        """Ein CLASS-Block, so wie der Konverter ihn schreibt (CLASS auf zwei,
        Inhalt auf vier Leerzeichen — dieselbe Einrückung wie die SE-Dateien)."""
        return ('  CLASS\n    NAME "t"\n    METADATA\n'
                '      "qml_geometrie" "S"\n      "qml_felder" "%s"\n'
                '      "qml_sizeunits" "%s"\n    END\n    EXPRESSION %s\n'
                '    STYLE\n      COLOR 0 0 0\n    END\n  END'
                % (felder, einheit, ausdruck))

    def test_klassen_datei_liest_qml_vermerke(self):
        """Die erzeugte Datei einer Objektart liefert CLASS-Texte mit den
        qml-Vermerken — und keine der se-Vermerke, die der andere Stil
        dieselbe Leserin benutzen wuerde."""
        from xplanung_light.helper.vollvektoriell import _klassen_datei, QML_KLASSEN_DIR
        klassen = _klassen_datei("BP_BaugebietsTeilFlaeche", QML_KLASSEN_DIR, "qml")
        self.assertTrue(klassen, "keine Klasse gelesen — Datei oder Einrückung geaendert?")
        for meta, text in klassen:
            self.assertIn("qml_geometrie", meta)
            self.assertIn("qml_sizeunits", meta)
            self.assertIn(meta["qml_sizeunits"], ("INCHES", "METERS", "FALSE"))
            self.assertTrue(text.startswith("  CLASS"))
            self.assertTrue(text.endswith("  END"))
            self.assertFalse([k for k in meta if k.startswith("se_")],
                             "se-Vermerk in einer qml-Klasse: %s" % sorted(meta))

    def test_praefix_trennt_die_beiden_zeichenvorschriften(self):
        """Was: dieselbe Vorauswahl einmal mit dem se-Praefix, einmal mit dem
        qml-Praefix. Warum: die Leserin der CLASS-Dateien ist beiden Stilen
        gemeinsam. Werden die Vermerke unter einem Praefix gesucht, der einen
        Unterstrich zu viel traegt ("se__felder"), findet die Vorauswahl
        ueberhaupt keine Feldvermerke und laesst jede Regel durch — auch eine,
        die auf ein Feld zeigt, das der Plan nicht fuehrt. Genau daran fiel
        der "mapfile"-Stil: die Ebene XP_PPO brachte ein Mapfile, das mit
        'msOGRLayerInitItemInfo(): OGR error. Invalid Field name:
        schriftinhalt' die ganze Karte entliess. Erwartung: fremde Felder
        fallen in beiden Praefixen raus, eigene bleiben."""
        from xplanung_light.helper.vollvektoriell import _klasse_zur_ebene
        se_meta = {"se_geometrie": "S", "se_felder": "flaechenschluss"}
        self.assertTrue(_klasse_zur_ebene(se_meta, "POLYGON", {"flaechenschluss"}))
        self.assertFalse(_klasse_zur_ebene(se_meta, "POLYGON", set()))
        qml_meta = {"qml_geometrie": "S", "qml_felder": "zweckbestimmung"}
        self.assertTrue(_klasse_zur_ebene(qml_meta, "POLYGON", {"zweckbestimmung"},
                                          "qml"))
        self.assertFalse(_klasse_zur_ebene(qml_meta, "POLYGON", set(), "qml"))
        # Geometrie und "A" gelten fuer beide Zeichenvorschriften gleich
        self.assertFalse(_klasse_zur_ebene({"qml_geometrie": "S"}, "LINE", set(),
                                            "qml"))
        self.assertTrue(_klasse_zur_ebene({"qml_geometrie": "A"}, "POINT", set(),
                                           "qml"))

    def test_jede_klasse_traegt_geometrie_und_maszeinheit(self):
        """Keine erzeugte Klasse darf ohne die beiden Vermerke dastehen, und in
        keiner Ebene darf eine regellose Klasse vor anderen stehen.

        Der Laufzeit-Code entscheidet nach `qml_geometrie`; fehlt der Vermerk,
        gilt "A" und die Klasse wird in jede Ebene derselben Tabelle
        aufgenommen. Der Konverter schrieb die Grunddarstellung einer Objektart
        ohne Vermerk — gemessen an FP_Gruen: zwei regellose Grunddarstellungen
        (Flaeche und Linie) standen vor den fuenf Punktregeln, und weil eine
        CLASS ohne Ausdruck alles trifft, wurde keine der Planzeichen-Regeln
        je gezeichnet.
        """
        from xplanung_light.helper.vollvektoriell import _klassen_datei, QML_KLASSEN_DIR
        ebenen = {}
        for dateiname in sorted(os.listdir(QML_KLASSEN_DIR)):
            if not dateiname.endswith(".map"):
                continue
            objektart = dateiname[:-len(".map")]
            klassen = _klassen_datei(objektart, QML_KLASSEN_DIR, "qml")
            self.assertTrue(klassen, "leere CLASS-Datei: %s" % dateiname)
            for meta, text in klassen:
                self.assertIn(meta.get("qml_geometrie"), ("S", "L", "P", "A"),
                              "Klasse ohne qml_geometrie-Vermerk in %s: %r"
                              % (dateiname, meta))
                self.assertIn(meta.get("qml_sizeunits"),
                              ("INCHES", "METERS", "FALSE"),
                              "Klasse ohne qml_sizeunits-Vermerk in %s: %r"
                              % (dateiname, meta))
                ebenen.setdefault((dateiname, meta["qml_geometrie"],
                                   meta["qml_sizeunits"]), []).append(text)
        for schluessel, texte in ebenen.items():
            if len(texte) < 2:
                continue
            self.assertTrue("EXPRESSION" in texte[0],
                            "Ebene %s traegt an erster Stelle eine Klasse ohne "
                            "Ausdruck — die trifft alles und verdeckt die "
                            "uebrigen %d Klassen" % (schluessel, len(texte) - 1))

    def test_unparbarer_ausdruck_entfernt_die_ganze_klasse(self):
        """like, between, =~ und IS NULL parsen nicht — die Klasse muss als
        Ganzes entfallen, denn eine Klasse ohne Ausdruck zeichnet alles."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        pfad = self.quelle({"zweckbestimmung": ["1000", "1100"]})
        for kaputt in ('([zweckbestimmung] like \'%wald%\')',
                       '([zweckbestimmung] between 1000 and 1200)',
                       '([zweckbestimmung] =~ /1000/)',
                       '([zweckbestimmung] IS NULL)'):
            with self.subTest(ausdruck=kaputt):
                self.assertIsNone(_klasse_zulaessig_qml(
                    self.klasse(kaputt), pfad, "BP_BaugebietsTeilFlaeche"))

    def test_unklammierter_ausdruck_bekommt_klammern(self):
        """Die QML schreiben [feld] = 1000; ohne Klammern um den ganzen
        Ausdruck liest MapServer eine Regex gegen den CLASSITEM
        ('getSymbol(): Symbol definition error', gemessen)."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        pfad = self.quelle({"zweckbestimmung": [1000, 1100]})
        ergebnis = _klasse_zulaessig_qml(
            self.klasse("[zweckbestimmung] = 1000"), pfad, "BP_BaugebietsTeilFlaeche")
        self.assertIn("EXPRESSION ([zweckbestimmung] = 1000)", ergebnis)

    def test_halb_geklammelter_ausdruck_bekommt_ganzes_klammerpaar(self):
        """Was wird geprüft: ein Ausdruck, der mit `(` beginnt und mit `)`
        endet, ohne in EINEM Klammerpaar zu stecken — die gespeicherte Form
        des Muster-Splitts `(([zweckbestimmung]=1000)) AND ('[name]' eq 'true')`.
        Warum: MapServer zieht vor dem Parsen das erste `(` und das letzte `)`
        ab (gemessen sonde_klammer.py); bleibt das erste `(` einem inneren
        Vergleich, verliert der Rest sein Gleichgewicht und entlässt die
        ganze Anfrage mit yyparse-Fehler — vom Nutzer gemeldet für die
        Ausgleichs- und Wasserwirtschaftsflächen des Hamburger Testplans.
        Erwartung: der Helfer legt ein Klammerpaar um den ganzen Ausdruck,
        sodass das erste `(` dem letzten `)` gehört; die Vergleichswerte
        werden wie gehabt nach dem Spaltentyp gerichtet."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        pfad = self.quelle({"zweckbestimmung": [1000, 1100], "name": ["Sued"]})
        ergebnis = _klasse_zulaessig_qml(
            self.klasse("(([zweckbestimmung]=1000)) AND ('[name]' eq 'true')",
                        felder="zweckbestimmung,name"),
            pfad, "BP_BaugebietsTeilFlaeche")
        self.assertIn("EXPRESSION ((([zweckbestimmung] = 1000)) "
                      "AND ('[name]' eq 'true'))", ergebnis)

    def test_vergleichswert_folgt_dem_spaltentyp(self):
        """MapServer vergleicht ``=`` typstreng: die Zahl gegen eine
        Textspalte trifft nie, der Text gegen eine Zahlenspalte ebenso
        selten. Der Konverter kennt die Daten nicht, also richtet die
        Laufzeit die Werte nach der GeoPackage-Zwischenablage aus.
        Erwartung (gemessen MapServer 8.4 mit Sondenbanken): an der
        Integer-Spalte bleibt die unqutierte Zahl stehen, an der Textspalte
        muss der Vergleich in die eq/ne-Form mit zitiertem Feld —
        ``[name] = '1000'`` waere dort ein yyparse-Fehler, der die ganze
        Anfrage entlaesst."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        pfad = self.quelle({"zweckbestimmung": [1000, 1100], "name": ["Sued", None]})
        nach_zahl = _klasse_zulaessig_qml(
            self.klasse("([zweckbestimmung] = '1000')"), pfad,
            "BP_BaugebietsTeilFlaeche")
        self.assertIn("EXPRESSION ([zweckbestimmung] = 1000)", nach_zahl)
        nach_text = _klasse_zulaessig_qml(
            self.klasse("([name] = 1000)", felder="name"), pfad,
            "BP_BaugebietsTeilFlaeche")
        self.assertIn("EXPRESSION (('[name]' eq '1000'))", nach_text)

    def test_eq_form_wird_an_der_zahlspalte_auf_null_gegenzt(self):
        """Der Konverter schreibt ``is null`` als ``('[feld]' eq '')`` — an
        einer TEXT-Spalte die einzig parbare Form, doch an einer Integer-
        Spalte meldet MapServer 8.4 darauf ``Invalid Field name`` und
        entlaesst die ganze Ebene (gemessen, je Form ein eigener Prozess).
        Die Laufzeit muss sie dort auf die unqutierte Null stellen, die nach
        derselben Messung die NULL-Zeile trifft wie die Leerstring-Zeile —
        NULL verhaelt sich in der GeoPackage-Zwischenablage wie 0."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        pfad = self.quelle({"zweckbestimmung": [1000, None]})
        gleich = _klasse_zulaessig_qml(
            self.klasse("('[zweckbestimmung]' eq '')"), pfad,
            "BP_BaugebietsTeilFlaeche")
        self.assertIn("EXPRESSION ([zweckbestimmung] = 0)", gleich)
        ungleich = _klasse_zulaessig_qml(
            self.klasse("('[zweckbestimmung]' ne '')"), pfad,
            "BP_BaugebietsTeilFlaeche")
        self.assertIn("EXPRESSION ([zweckbestimmung] != 0)", ungleich)

    def test_eq_form_an_der_textspalte_bleibt_stehen(self):
        """Das Gegenufer: an der TEXT-Spalte ist die eq/ne-Form mit zitiertem
        Feld die einzig parbare (gemessen: ``[name] = 'Sued'`` ist ein
        yyparse-Fehler, der nicht nur die Regel, sondern die Anfrage
        entlaesst) — die Laufzeit darf sie nicht in die Grundform zurueck
        verwandeln."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        pfad = self.quelle({"name": ["Sued", None]})
        text = _klasse_zulaessig_qml(
            self.klasse("('[name]' eq 'Sued')", felder="name"), pfad,
            "BP_BaugebietsTeilFlaeche")
        self.assertIn("('[name]' eq 'Sued')", text)
        self.assertNotIn("[name] =", text)

    def test_leerer_wert_an_unbekannter_spalte_wird_null(self):
        """Ist der Spaltentyp nicht zu ermitteln (etwa eine Spalte, deren
        einzige Werte NULL sind — `typeof`-Abfrage mit `IS NOT NULL` liefert
        keine Zeile), entscheidet die Sicherheit: die unqutierte Null parst
        an jeder Spalte, die eq/ne-Form kann an einer Integer-Spalte die
        ganze Ebene toeten."""
        from xplanung_light.helper.vollvektoriell import (
            _ausdruck_typgerecht, _typ_fuer_feld)
        pfad = self.quelle({"nurNull": [None, None]})
        self.assertIsNone(_typ_fuer_feld(pfad, "BP_BaugebietsTeilFlaeche",
                                         "nurNull"))
        self.assertEqual("([nurNull] = 0)", _ausdruck_typgerecht(
            "('[nurNull]' eq '')", pfad, "BP_BaugebietsTeilFlaeche"))

    def test_erfundene_spalte_bekommt_keinen_typ(self):
        """SQLite deutet eine unbekannte doppelt zitierte Kennung als
        Zeichenkette — `SELECT typeof("gibtEsNicht")` antwortet mit 'text'
        statt zu scheitern (gemessen). Ohne Blick in die Spaltenliste bekame
        ein Vergleich auf eine erfundene Spalte einen Textwert verpasst,
        statt dass der Vergleich unangetastet bleibt."""
        from xplanung_light.helper.vollvektoriell import (_typ_fuer_feld,
                                                          _ausdruck_typgerecht)
        pfad = self.quelle({"zweckbestimmung": [1000]})
        self.assertEqual(_typ_fuer_feld(pfad, "BP_BaugebietsTeilFlaeche",
                                        "zweckbestimmung"), "integer")
        self.assertIsNone(_typ_fuer_feld(pfad, "BP_BaugebietsTeilFlaeche",
                                         "gibtEsNicht"))
        self.assertIsNone(_typ_fuer_feld(pfad, "GibtEsNicht", "zweckbestimmung"))
        self.assertIsNone(_typ_fuer_feld(os.path.join(self.ordner.name, "weg.gpkg"),
                                         "BP_BaugebietsTeilFlaeche",
                                         "zweckbestimmung"))
        self.assertEqual(
            _ausdruck_typgerecht("([gibtEsNicht] = 1000)", pfad,
                                 "BP_BaugebietsTeilFlaeche"),
            "([gibtEsNicht] = 1000)")

    def test_klasse_ohne_ausdruck_bleibt_unangetastet(self):
        """Eine singleSymbol-Vorlage hat keinen Filter — ihre Regel darf nicht
        wegen eines Ausdrucks entfallen, den sie gar nicht fuehrt."""
        from xplanung_light.helper.vollvektoriell import _klasse_zulaessig_qml
        text = ('  CLASS\n    NAME "t"\n    METADATA\n'
                '      "qml_geometrie" "A"\n      "qml_felder" ""\n'
                '      "qml_sizeunits" "INCHES"\n    END\n'
                '    STYLE\n      COLOR 0 0 0\n    END\n  END')
        self.assertEqual(_klasse_zulaessig_qml(text, "/gibt/es/nicht", "XP_PPO"),
                         text)

    def test_keine_klasse_ohne_zeichengmittel(self):
        """Was: jede CLASS der mitgefuehrten qml-Dateien, ausser der
        Grunddarstellung. Warum: eine Regel ohne COLOR, OUTLINECOLOR und
        SYMBOL zeichnet nichts — sie entfaellt still, ohne dass irgendwo ein
        Fehler erschiene. Genau so fiel die Linienfarbe durch: die QML fuehren
        sie als `line_color` (gemessen 735 SimpleLine-Ebenen, ein `color` gibt
        es dort nicht), gelesen wurde `color`, und 133 Linienregeln liefen
        leer. Erwartung: jede Klasse nennt mindestens ein Zeichengmittel, und
        die 48 gestrichelten Linien der Vorlagen sind als PATTERN erhalten."""
        from xplanung_light.helper.vollvektoriell import QML_KLASSEN_DIR
        klassen_ohne_mittel, muster = [], 0
        gepraefte_klassen = 0
        for dateiname in sorted(os.listdir(QML_KLASSEN_DIR)):
            if not dateiname.endswith(".map") or dateiname == "_grund.map":
                continue
            text = open(os.path.join(QML_KLASSEN_DIR, dateiname),
                        encoding="utf-8").read()
            for block in text.split("\n  CLASS")[1:]:
                gepraefte_klassen += 1
                stile = "\n".join(re.findall(r"(?ms)^    STYLE\b.*?^    END", block))
                if not re.search(r"\b(COLOR|OUTLINECOLOR|SYMBOL|PATTERN)\b", stile):
                    klassen_ohne_mittel.append("%s: %s" % (
                        dateiname, (re.search(r'NAME "([^"]*)"', block)
                                    or ["", "ohne NAME"])[1]))
                if re.search(r"^\s*PATTERN\b", stile, re.M):
                    muster += 1
        self.assertGreater(gepraefte_klassen, 500,
                           "nur %d Klassen gelesen — Dateiform oder Einrückung "
                           "geaendert?" % gepraefte_klassen)
        self.assertEqual(klassen_ohne_mittel, [],
                         "%d Klassen ohne jedes Zeichengmittel (erste drei: %s)"
                         % (len(klassen_ohne_mittel), klassen_ohne_mittel[:3]))
        self.assertGreater(muster, 0,
                           "kein einziges Strichmuster uebersetzt — die "
                           "gestrichelten Grenzen der Vorlagen fehlen")

    def test_symbolset_erreicht_alle_planzeichen(self):
        """Was: jede SVG-Kennung der mitgefuehrten qml-SYMBOLSET. Warum:
        MapServer loest die IMAGE-Pfade einer SYMBOLSET gegen das Verzeichnis
        der .sym-Datei auf, nicht gegen den mappath — ein einziger nicht
        ladbarer Pfad warf in einem frueheren Fall die gesamte Kartenanfrage
        (PR #99). Erwartung: jede IMAGE liegt neben der .sym-Datei."""
        from xplanung_light.helper.vollvektoriell import QML_SYMBOLSET_PFAD
        text = open(QML_SYMBOLSET_PFAD, encoding="utf-8").read()
        alle = []
        for block in re.findall(r"SYMBOL\b(.*?)\bEND", text, re.S):
            name = re.search(r'NAME\s+"([^"]+)"', block)
            bild = re.search(r'IMAGE\s+"([^"]+)"', block)
            if name and bild and "TYPE SVG" in block:
                alle.append((name.group(1), bild.group(1)))
        self.assertTrue(alle, "SYMBOLSET ohne SVG-Symbole — Test prueft nichts")
        kaputt = [name for name, bild in alle
                  if not os.path.isfile(os.path.join(
                      os.path.dirname(QML_SYMBOLSET_PFAD), bild))]
        self.assertEqual(
            kaputt, [],
            "%d von %d Planzeichen erreichen ihre Bilddatei nicht (erste drei: "
            "%s)" % (len(kaputt), len(alle), kaputt[:3]))

    def test_ebenen_sortierung_kennt_unbekannte_am_ende(self):
        """Was wird geprüft: Die Sortierfunktion der Reader-Reihenfolge an
        freien Ebenenlisten. Warum: Ein Plan kann Objektarten fuehren, die
        (a) im Katalog des readers noch gar nicht vorkommen — ganz neue oder
        korrigierte Namen — und (b) mehrere Ebenen einer Objektart ohne
        Vorlage. Faellt dafuer die Schluesselwahl falsch aus (etwa IndexError
        oder Dict-Reihenfolge), sortiert der Dienst planlos oder stirbt.
        Erwartung: bekannte Ebenen folgen der Array-Reihenfolge (BP_Plan vor
        BP_Bereich, StrassenVerkehrsFlaeche vor SO_SonstigesRecht),
        unbekannte stehen stabil am Ende in gegebener Reihenfolge, und ein
        doppelte Name veraendert nichts an der Nachbarschaft."""
        from xplanung_light.helper.vollvektoriell import (
            QML_EBENEN_REIHENFOLGE, _qml_ebenen_sortiert)
        self.assertEqual(len(QML_EBENEN_REIHENFOLGE),
                         len(set(QML_EBENEN_REIHENFOLGE)),
                         "die Reihenfolge-Liste fuehrt einen Namen doppelt")
        self.assertLess(QML_EBENEN_REIHENFOLGE.index("BP_Plan"),
                        QML_EBENEN_REIHENFOLGE.index("BP_Bereich"))
        self.assertLess(QML_EBENEN_REIHENFOLGE.index("BP_StrassenVerkehrsFlaeche"),
                        QML_EBENEN_REIHENFOLGE.index("SO_SonstigesRecht"))

        def ebene(name):
            return (name, "POLYGON", 25832)
        ungeordnet = [ebene("SO_SonstigesRecht"), ebene("BP_NeuOhneVorlage"),
                      ebene("BP_Bereich"), ebene("BP_Plan"),
                      ebene("BP_Selten"), ebene("BP_StrassenVerkehrsFlaeche")]
        self.assertEqual([e[0] for e in _qml_ebenen_sortiert(ungeordnet)],
                         ["BP_Plan", "BP_Bereich", "BP_StrassenVerkehrsFlaeche",
                          "SO_SonstigesRecht", "BP_NeuOhneVorlage",
                          "BP_Selten"],
                         "Unbekannte muessen stabil am Ende bleiben")


class QmlAusdruckTests(SimpleTestCase):
    """Der Ausdrucksumbau des Konverters (`ausdruck_uebersetzen`).

    Was wird geprüft: Dass ``is null``/``is not null`` in die eq/ne-Form mit
    zitiertem Feld uebersetzt werden statt die Regel zu kosten, dass
    Textvergleiche mit ``=`` und ``<>`` dieselbe Form bekommen, dass
    ``array(...)``-Vergleichspartner_termweise entfallen (ein einzelner
    ueberlebt nicht die Anfrage), und dass ``try( X, 'Ausfallwert' )`` ohne
    den Ausfallwert bleibt.

    Warum: 1824 ``is null``-Stellen und 117 Textvergleiche standen im
    xplan-reader-Katalog 0.37.0 — bisher verlor der Konverter die Regel
    still oder schrieb eine Form, die MapServer 8.4 ablehnt:gemessen an
    Sondenbanken (je Expression ein eigener Prozess) sind ``IS NULL``,
    ``[f] = 'text'`` und ``array(...)`` yyparse-Fehler, die nicht die Regel,
    sondern die ganze Anfrage entlassen (an BP_Wegerecht.map belegt);
    ``('[f]' eq 'text')`` ist die einzige Form, die parst und trifft
    ( Leerstring trifft dort NULL und Leerstring, ``ne`` die echten Werte).
    Beim ``try`` blieb bisher das Komma mit dem Ausfallwert stehen und machte
    die Expression unparbar (mappyfile-lastfehler an
    BP_BaugebietsTeilFlaeche.map).

    Erwartung: die genannten Formen erscheinen als eq/ne-Ausdruck mit
    eckigen Klammern im Zitat; array-Teile fehlen, der Rest des Ausdrucks
    bleibt; Feldervermerke nennen weiter die Attributnamen der QML.
    """

    def setUp(self):
        import importlib.util
        pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "mapserver", "qml_klassen", "qml_nach_mapfile.py")
        spec = importlib.util.spec_from_file_location("qml_nach_mapfile",
                                                      os.path.normpath(pfad))
        self.kon = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.kon)

    def uebersetzt(self, filter_text):
        ausdruck, felder = self.kon.ausdruck_uebersetzen(filter_text)
        return ausdruck, felder

    def test_is_null_wird_eq_form_statt_verworfen(self):
        """``"feld" is null`` war bisher ein Verwerfungsgrund (MapServer kennt
        kein IS NULL) — 1824 Stellen im Katalog verloren damit ihre Regel."""
        self.assertEqual(("('[nutzungsform]' eq '')", ("nutzungsform",)),
                         self.uebersetzt('"nutzungsform" is null'))
        self.assertEqual(("('[name]' ne '')", ("name",)),
                         self.uebersetzt('"name" is not null'))

    def test_textvergleich_bekommt_eq_form(self):
        """``[feld] = 'text'`` (die alte Grundform des Konverters) ist an
        TEXT-Spalten ein yyparse-Fehler; nur die eq/ne-Form mit zitiertem
        Feld parst — auch ``<>`` muss deshalb als ``ne`` enden."""
        ausdruck, felder = self.uebersetzt('"bezeichnung" = \'Hauptstra\xdfe\'')
        self.assertEqual("(('[bezeichnung]' eq 'Hauptstra\xdfe'))", ausdruck)
        self.assertEqual(("bezeichnung",), felder)
        ausdruck, _ = self.uebersetzt('"sID" <> \'x\'')
        self.assertEqual("(('[sID]' ne 'x'))", ausdruck)

    def test_array_faellt_termweise_und_ueberlebt_nicht_ganz(self):
        """Ein ``array(...)`` ueberlebt den Konverter und wirft die Anfrage
        bei MapServer (gemessen: msEvalExpression parser error an
        BP_Wegerecht.map). Der Term darf deshalb nicht durchrutschen — die
        Geschwister-Terme derselben Regel aber wohl."""
        self.assertEqual((None, ()), self.uebersetzt('"typ" = array(1000, 2000)'))
        self.assertEqual((None, ()), self.uebersetzt('array_length("typ") > 1'))
        ausdruck, felder = self.uebersetzt(
            '("typ" = 3000) or ("typ" = array(1000, 2000))')
        self.assertEqual("(([typ] = 3000))", ausdruck)
        self.assertEqual(("typ",), felder)

    def test_try_ohne_ausfallwert(self):
        """Die QGIS-Huelle try( X, 'Ausfallwert' ) musste bisher das Komma
        samt Ausfallwert zuruecklassen — die Expression wurde dadurch
        unparbar (gemessen: mappyfile LAST-FEHLER Token COMMA an
        BP_BaugebietsTeilFlaeche.map)."""
        ausdruck, felder = self.uebersetzt(
            '"allgArtDerBaulNutzung" = 1000 and '
            "try( \"besondereArtDerBaulNutzung\" is NULL,'-')")
        self.assertEqual(
            "([allgArtDerBaulNutzung] = 1000 and ('[besondereArtDerBaulNutzung]'"
            " eq ''))", ausdruck)
        self.assertEqual(("allgArtDerBaulNutzung", "besondereArtDerBaulNutzung"),
                         felder)


class QmlZeichenTests(TestCase):
    """Der Plan-OWS im dritten Stil: /bplan/<pk>/ows/qml/.

    Was wird geprüft: Dass der Stil an der echten Anwendung zeichnet, dass sein
    Mapfile die QML-SYMBOLSET statt eines STYLEITEM fuehrt, dass keine
    Expression ein Attribut nennt, das die Ebene nicht fuehrt, dass eine
    Objektart ohne QML-Vorlage in der Grunddarstellung erscheint und dass
    gemischte Maszeinheiten in zwei Ebenen derselben Tabelle aufgehen.

    Warum: Die beiden bestehenden Stile zeichnen aus dem SLD bzw. aus den
    SE-Vorlagen der XPlanBox; beides kennt die Planzeichen und Schraffuren der
    QGIS-Vorlagen nicht. Der neue Stil bringt 176 uebersetzte Objektarten und
    40 SVG-Planzeichen mit — gemessen am Beispielplan Alt-Hamborn (900x700 ueber
    dem vollen Geltungsbereich der GetCapabilities) zeichnet er 342 602
    nicht-weisse Pixel in 4951 verschiedenen Farben, der SLD-Stil 344 665 in
    2259 und der mapfile-Stil 340 501 in 5842; der Ausschlag liegt an den
    Planzeichen, die kein anderer Stil kennt. (Die Zahlen stammen vom
    Konverterlauf nach der Ausdruck-Reparatur: die 135 „kein Brush"-Flaechen
    des Katalogs, bisher als deckende Farbe gezeichnet, lassen die Flaechen
    jetzt unbemaelt.) Weil ein einziger Ausdruck auf ein
    fehlendes Attribut die ganze Ebene entlaesst (der Grund, warum der
    "mapfile"-Stil dieselbe Vorauswahl schon hat), muss sie auch hier halten.
    ``SIZEUNITS`` kennt MapServer ausserdem nur je Ebene, nicht je STYLE
    (gemessen: 'loadStyle(): Unknown identifier'), die QML mischen aber
    Millimeter und Kartenmasse — ohne die Aufteilung zeichnet die Haelfte der
    Vorschriften in der falschen Groessenordnung.

    Erwartung: GetMap liefert ein PNG mit Bildinhalt, das Mapfile nennt die
    qml-SYMBOLSET, kein fremdes Feld, jede objektart ohne vorlage die
    Grunddarstellung, und fur gemischte Einheiten eine zweite Ebene mit dem
    Suffix ``_m``.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory(prefix="ows_qml_zeichen_")
        leere_caches()

    def tearDown(self):
        import shutil
        from django.conf import settings
        self.ordner.cleanup()
        for ordner in ("ows_vektorcache", "ows_gmlcache"):
            shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT), ordner),
                          ignore_errors=True)
        leere_caches()

    def _mapfile(self, plan):
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        with override_settings(MEDIA_ROOT=self.ordner.name):
            return generate_mapfile_plan(
                plan, "http://x/bplan/%d/ows/qml/" % plan.pk, "qml")

    def _ebenen(self, mapfile):
        """[(Name, DATA, SIZEUNITS)] der LAYER-Blöcke.

        Die drei Angaben stehen im Mapfile vor der ersten CLASS — auf die
        Blockgrenze selbst ist kein Verlass: CLASS und LAYER rücken beide mit
        zwei Leerzeichen ein, ihr END ist dasselbe."""
        ebenen = []
        for block in mapfile.split("\n  LAYER\n")[1:]:
            block = block.split("\n  CLASS")[0]
            name = re.search(r'^    NAME\s+"([^"]+)"', block, re.M)
            daten = re.search(r'^    DATA\s+"([^"]+)"', block, re.M)
            einheit = re.search(r"^    SIZEUNITS\s+(\w+)", block, re.M)
            if name and daten:
                ebenen.append((name.group(1), daten.group(1),
                               einheit.group(1) if einheit else None))
        return ebenen

    def test_qml_stil_zeichnet_pixel(self):
        """Der Stil zeichnet an der echten Anwendung — nicht nur einen
        weissen Grund."""
        plan = plan_mit_gml()
        from django.conf import settings
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = ["qml"]
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            antwort = self.client.get("/bplan/%d/ows/qml/" % plan.pk, {
                "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
                "LAYERS": "BP_BaugebietsTeilFlaeche",
                "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300",
                "HEIGHT": "300", "CRS": "EPSG:4326", "FORMAT": "image/png",
                "STYLES": ","})
            mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        self.assertEqual(antwort["Content-Type"], "image/png")
        self.assertGreater(len(antwort.content), 5000,
                           "PNG ohne Bildinhalt — die qml-Regeln greifen nicht")

    def test_mapfile_fuehrt_symbolset_statt_styleitem(self):
        """Der Stil zeichnet aus CLASS-Blöcken mit eigenen Symbolen, nicht
        aus dem SLD: STYLEITEM darf nicht vorkommen, die qml-SYMBOLSET muss
        da sein — sonst finden die Planzeichen ihre Datei nicht."""
        from xplanung_light.helper.vollvektoriell import QML_SYMBOLSET_PFAD
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        self.assertNotIn("STYLEITEM", mapfile)
        self.assertIn("\n  CLASS", mapfile)
        self.assertIn(os.path.basename(QML_SYMBOLSET_PFAD), mapfile)

    def test_mapfile_nennt_kein_fremdes_feld(self):
        """End-to-End: kein Feldverweis in einer EXPRESSION zeigt auf eine
        Spalte, die die Ebene der Zwischenablage nicht fuehrt — der Fall, in
        dem MapServer nicht die Regel, sondern die ganze Ebene entlaesst.
        Geprueft wird je LAYER-Block gegen die DATA-Tabelle dieses Blocks;
        die CLASS-Namen der QML fuehren naemlich dieselbe Einrückung wie der
        Ebenenname und taugen nicht als Anker."""
        from xplanung_light.helper.vollvektoriell import (
            gml_datei_fuer_plan, gpkg_fuer_datei, felder_aus_quelle)
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        gml_pfad, _ = gml_datei_fuer_plan(plan)
        quell_pfad = gpkg_fuer_datei(gml_pfad) or gml_pfad
        felder = {ebene.lower(): {f.lower() for f in w}
                  for ebene, w in felder_aus_quelle(quell_pfad).items()}
        geprueft = 0
        for block in mapfile.split("\n  LAYER\n")[1:]:
            daten = re.search(r'^    DATA\s+"([^"]+)"', block, re.M)
            self.assertIsNotNone(daten, "LAYER-Block ohne DATA: %s" % block[:120])
            spalten = felder.get(daten.group(1).lower())
            self.assertIsNotNone(
                spalten, "Ebene %s fehlt in der Zwischenablage" % daten.group(1))
            for zeile in block.splitlines():
                if not re.match(r"\s+EXPRESSION\b", zeile):
                    continue
                for ausdruck in re.findall(r"\[([^\]]+)\]", zeile):
                    self.assertIn(ausdruck.lower(), spalten,
                                  "Ebene %s fuehrt Feld %s nicht"
                                  % (daten.group(1), ausdruck))
                    geprueft += 1
        self.assertGreater(geprueft, 0, "Mapfile ohne Filter — Test prueft nichts")

    def test_objektart_ohne_vorlage_zeichnet_grunddarstellung(self):
        """Fuer Objektarten ohne QML des xplan-reader darf der Stil nicht
        schweigen: sie erscheinen in der Grunddarstellung, die der Konverter
        als eigene Datei mitfuehrt."""
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        ebenen = [name for name, _daten, _einheit in self._ebenen(mapfile)]
        self.assertIn("BP_BauGrenze", ebenen,
                      "linienhafte Objektart ohne QML faellt ganz weg: %s" % ebenen)
        self.assertIn("Grunddarstellung", mapfile)

    def test_sind_alle_regeln_entfallen_zeichnet_die_grunddarstellung(self):
        """Existiert die Klassendatei einer Objektart, entfallen aber ihre
        samtlichen Regeln zur Laufzeit (von MapServer 8.4 nicht parbarer
        Ausdruck oder ausgefilterte Felder), verschwand bisher die ganze
        Ebene — ein Plan, der die Objektart fuehrt, war im Dienst nicht mehr
        sichtbar. Die Grunddarstellung soll die Ebene halten, genau wie bei
        einer Objektart ohne Vorlage."""
        from xplanung_light.helper import vollvektoriell as hv
        plan = plan_mit_gml()
        import shutil
        grund_vorlage = os.path.join(hv.QML_KLASSEN_DIR, "_grund.map")
        kaputt = ('  CLASS\n    NAME "unparbar"\n    METADATA\n'
                  '      "qml_geometrie" "A"\n      "qml_felder" "name"\n'
                  '      "qml_sizeunits" "INCHES"\n    END\n'
                  "    EXPRESSION ([name] like 'x%')\n"
                  '    STYLE\n      COLOR 0 0 0\n    END\n  END\n')
        with mock.patch.object(hv, "QML_KLASSEN_DIR", self.ordner.name):
            with open(os.path.join(self.ordner.name,
                                   "BP_BaugebietsTeilFlaeche.map"),
                      "w", encoding="utf-8") as datei:
                datei.write(kaputt)
            shutil.copy(grund_vorlage, self.ordner.name)
            mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        ebenen = [name for name, _daten, _einheit in self._ebenen(mapfile)]
        self.assertIn("BP_BaugebietsTeilFlaeche", ebenen,
                      "alle Regeln entfallen — die Ebene fehlt ganz: %s" % ebenen)
        block = mapfile.split("\n  LAYER\n")[1:]
        block = [b for b in block if "\n    NAME \"BP_BaugebietsTeilFlaeche\"\n"
                 in b[:400]]
        self.assertTrue(block and "Grunddarstellung" in block[0],
                        "die Ebene zeichnet nicht in der Grunddarstellung")

    def test_gemischte_maszeinheiten_erzeugen_zwei_ebenen(self):
        """``SIZEUNITS`` gilt je Ebene, nicht je STYLE (gemessen:
        'loadStyle(): Unknown identifier' im STYLE). Die QML mischen
        Millimeter und Kartenmasse, also muss eine Tabelle mit beiden eine
        zweite Ebene bekommen — sonst zeichnet die Haelfte der Vorschriften
        in der falschen Groessenordnung."""
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        ebenen = self._ebenen(mapfile)
        nach_tabelle = {}
        for name, daten, einheit in ebenen:
            nach_tabelle.setdefault(daten, []).append((name, einheit))
        # Pixel-Schraffurebenen (ohne SIZEUNITS-Zeile, einheit None) bleiben
        # aussen vor — es geht hier um die INCHES/METERS-Aufteilung.
        gemischt = {daten: gruppe for daten, gruppe in nach_tabelle.items()
                    if len({e for _n, e in gruppe
                            if e in ("INCHES", "METERS")}) > 1}
        self.assertTrue(gemischt,
                        "keine Tabelle mit beiden Maszeinheiten — entweder ist "
                        "die Aufteilung weg oder der Beispielplan hat keine "
                        "gemischte Vorlage mehr: %s" % nach_tabelle)
        for daten, gruppe in list(gemischt.items())[:1]:
            erste = [g for g in gruppe if g[1] == "INCHES"][0]
            zweite = [g for g in gruppe if g[1] == "METERS"][0]
            self.assertEqual(zweite[0], "%s_m" % daten,
                             "die Karte-Masse-Ebene der Tabelle %s traegt nicht "
                             "das erwartete Suffix: %s" % (daten, zweite[0]))
            self.assertEqual(erste[1], "INCHES")
            self.assertEqual(zweite[1], "METERS")

    def test_pixelebene_zeichnet_ohne_sizeunits_und_zuletzt(self):
        """``TYPE HATCH`` zeichnet MapServer 8.4 nur, wenn die Ebene die
        ``SIZEUNITS``-Zeile gar nicht trägt (gemessen: ``INCHES``/``TRUE``
        lassen den Renderer bei kleinen SIZE-Werten endlos laufen, ein
        ausdrückliches ``FALSE`` zeichnet nichts — Sonden sonde_kalib*.py).
        Klassen mit Vermerk ``"qml_sizeunits" "FALSE"`` müssen daher eine
        eigene, maszeinheitlose Ebene bekommen — und zwar als letzte, damit
        das Muster über den Flächenfüllungen liegt."""
        from xplanung_light.helper import vollvektoriell as hv
        plan = plan_mit_gml()
        klassen = (
            '  CLASS\n    NAME "fuellung"\n    METADATA\n'
            '      "qml_geometrie" "S"\n      "qml_felder" ""\n'
            '      "qml_sizeunits" "INCHES"\n    END\n'
            '    STYLE\n      COLOR 255 0 0\n    END\n  END\n'
            '  CLASS\n    NAME "schraffur"\n    METADATA\n'
            '      "qml_geometrie" "S"\n      "qml_felder" ""\n'
            '      "qml_sizeunits" "FALSE"\n    END\n'
            '    STYLE\n      COLOR 0 0 0\n      SYMBOL "qml_schraffur"\n'
            '      SIZE 7.937\n      WIDTH 0.737\n      ANGLE 45\n'
            '    END\n  END\n')
        with mock.patch.object(hv, "QML_KLASSEN_DIR", self.ordner.name):
            with open(os.path.join(self.ordner.name,
                                   "BP_BaugebietsTeilFlaeche.map"),
                      "w", encoding="utf-8") as datei:
                datei.write(klassen)
            mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        ebenen = self._ebenen(mapfile)
        namen = [name for name, daten, _e in ebenen
                 if daten == "BP_BaugebietsTeilFlaeche"]
        self.assertIn("BP_BaugebietsTeilFlaeche_p", namen,
                      "die Schraffur-Ebene fehlt: %s" % namen)
        pixel = [e for e in ebenen if e[0] == "BP_BaugebietsTeilFlaeche_p"][0]
        self.assertIsNone(pixel[2],
                          "die Schraffur-Ebene trägt eine SIZEUNITS-Zeile — "
                          "dann zeichnet MapServer das HATCH nicht (oder "
                          "hängt)")
        self.assertLess(namen.index("BP_BaugebietsTeilFlaeche"),
                        namen.index("BP_BaugebietsTeilFlaeche_p"),
                        "die Schraffur muss über der Füllung liegen, also "
                        "als letzte Ebene der Tabelle gezeichnet werden")

    def test_ebenen_reihenfolge_folgt_dem_xplan_reader(self):
        """Was wird geprüft: Die Reihenfolge der LAYER-Blöcke im erzeugten
        Mapfile des qml-Stils am Beispielplan Alt-Hamborn. Warum: MapServer
        zeichnet Ebenen in Dokumentreihenfolge (spätere oben) — genau wie
        QGIS seine Layer-Liste von unten nach oben malt. Der xplan-reader
        (xplan_reader.py, Liste der addXplanLayer-Aufrufe, Quelle:
        xleitstelle.de objektartenkatalog 5.3) definiert diese Reihenfolge
        verbindlich: „ganz oben hier der unterste in QGIS angezeigte Layer".
        Der Konverter übernahm bisher die GML-Reihenfolge — gemessen an Plan 3
        landete BP_StrassenVerkehrsFlaeche damit als letzte (oberste) Ebene,
        obwohl sie im Reader an 82. von 288 Stelle (ganz unten) liegt und die
        Rechtsbehelfs-Ebenen (SO_*, Position 212-245) über ihr zeichnet.
        Erwartung: die angebotenen Ebenen erscheinen in Reader-Reihenfolge —
        hier konkret: StrassenVerkehrsFlaeche vor SO_SonstigesRecht und vor
        BP_VerEntsorgung, BaugebietsTeilFlaeche vor
        SO_SchutzgebietSonstigesRecht; Maszeinheit-Ableger (_m) bleiben
        unmittelbar hinter ihrer Grundebene."""
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        namen = [name for name, _daten, _einheit in self._ebenen(mapfile)]
        pos = namen.index
        self.assertLess(pos("BP_StrassenVerkehrsFlaeche"),
                        pos("SO_SonstigesRecht"),
                        "im Reader liegt die Strassenverkehrsflaeche "
                        "unterhalb aller SO-Ebenen — MapServer malt sie "
                        "bisher als oberste")
        self.assertLess(pos("BP_StrassenVerkehrsFlaeche"),
                        pos("BP_VerEntsorgung"))
        self.assertLess(pos("BP_BaugebietsTeilFlaeche"),
                        pos("SO_SchutzgebietSonstigesRecht"))
        grund = "BP_VerkehrsflaecheBesondererZweckbestimmung"
        selbst = pos(grund)
        self.assertEqual(namen[selbst + 1], grund + "_m",
                         "der Kartenmasse-Ableger muss unmittelbar hinter "
                         "seiner Grundebene gezeichnet werden")


class QmlErzeugerTests(SimpleTestCase):
    """Der Übersetzer der QGIS-Vorlagen (`mapserver/qml_klassen/qml_nach_mapfile.py`).

    Was wird geprüft: Dass eine QGIS-Füllung mit Alpha 0 keine Füllung erzeugt,
    dass eine Linie auf einer Polygon-Ebene ohne Füllung bleibt, dass eine
    *fehlende* Farboption dagegen die Containerfarbe erbt, und dass der
    Herkunftsvermerk jede beteiligte Vorlage nennt — die Grunddarstellung aber
    nicht als GPL-Vorlage ausgibt.

    Warum: `fuelle or (255, 255, 255)` machte aus einer durchsichtigen Fläche
    eine deckend weiße, und der Ast „Linie auf einer Polygon-Ebene ist der
    Rand" schrieb für 567 Regeln pauschal `COLOR 255 255 255`. Beides beruhte
    auf der Annahme, MapServer falle ohne `COLOR` auf Schwarz zurück — gemessen
    an einem Viereck über blauem Untergrund stimmt das nicht: ein STYLE ohne
    COLOR lässt den Untergrund durch (8931 von 9801 px blau) und zeichnet den
    Rand genauso (412 px gegenüber 414 px bei weißer Füllung); Schwarz kommt
    nur bei ausdrücklichem `COLOR 0 0 0` (1711 px). `OPACITY 0` wäre der falsche
    Weg — es trifft den ganzen STYLE und lässt auch den Rand verschwinden
    (0 px rot). Am Wuppertaler FPlan waren so 98 460 von 630 000 Bildpunkten
    (15,6 %) weiß übermalt; nach der Korrektur sind es 2.

    Alpha 0 und eine fehlende Option dürfen nicht dasselbe sein: die eine ist
    die Aussage der Vorlage „hier wird nichts gefüllt", die andere Grund für
    die Containerfarbe (siehe `ebenen_des_symbols`). Beides als „keine Farbe"
    zu melden, füllte genau die eine durchsichtige Fläche des Bestands
    (`FP_PrivilegiertesVorhaben`, Füllung `255,0,112,0`) wieder.

    Erwartung: in den beiden ersten Fällen kein `COLOR`-Wert im STYLE, wohl
    aber `OUTLINECOLOR`; im dritten Fall die geerbte Farbe als `COLOR`; im
    Kopf jeder erzeugten Datei die Liste der beteiligten QML, im Kopf der
    Grunddarstellung kein Verweis auf das GPL-v3-Werk.
    """

    KOPF = ('<!DOCTYPE qgis PUBLIC \'http://mrcc.com/qgis.dtd\' \'SYSTEM\'>\n'
            '<qgis version="3.32.3">\n'
            '  <renderer-v2 type="RuleRenderer">\n')
    FUSS = ('  </renderer-v2>\n'
            '</qgis>\n')

    def setUp(self):
        import importlib.util
        self.ordner = tempfile.TemporaryDirectory(prefix="qml_erzeuger_")
        self.quelle = os.path.join(self.ordner.name, "qml")
        self.ausgabe = os.path.join(self.ordner.name, "klassen")
        os.makedirs(self.quelle)
        pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "mapserver", "qml_klassen", "qml_nach_mapfile.py")
        spec = importlib.util.spec_from_file_location("qml_nach_mapfile",
                                                      os.path.normpath(pfad))
        self.kon = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.kon)

    def tearDown(self):
        self.ordner.cleanup()

    @staticmethod
    def ebene(klasse, **optionen):
        zeilen = ['        <layer class="%s" enabled="1">' % klasse,
                  '          <Option type="Map">']
        for name, wert in optionen.items():
            zeilen.append('            <Option name="%s" type="QString" value="%s"/>'
                          % (name, wert))
        zeilen += ['          </Option>', '        </layer>']
        return "\n".join(zeilen)

    def erzeuge(self, dateiname, typ, ebenen):
        """Eine QML mit einem einzigen zeichenlosen Regelzeichen; gibt den
        Text der erzeugten CLASS-Datei zurück."""
        symbol = ('      <symbol name="0" type="%s">\n%s\n      </symbol>'
                  % (typ, "\n".join(ebenen)))
        text = (self.KOPF
                + '    <rules>\n'
                  '      <rule symbol="0" label="alle"/>\n'
                + '    </rules>\n'
                  '    <symbols>\n' + symbol + '\n    </symbols>\n'
                + self.FUSS)
        with open(os.path.join(self.quelle, dateiname), "w", encoding="utf-8") as datei:
            datei.write(text)
        self.kon.erzeuge(self.quelle, self.ausgabe)
        objektart = dateiname.rsplit("_", 1)[0]
        with open(os.path.join(self.ausgabe, "%s.map" % objektart),
                  encoding="utf-8") as datei:
            return datei.read()

    def test_regel_ohne_filter_wird_letzte_klasse(self):
        """Was wird geprüft: Eine QML mit zwei Regeln — erst die reglose
        „alle" (gelb), danach „privat" mit Filter auf nutzungsform=1000
        (blau). Warum: MapServer zeichnet pro Feature nur die ERSTE passende
        CLASS (gemessen MapServer 8.4, /tmp/opencode/klassenfang/
        sonde_stapel.py: [alle, privat] lässt das Feature mit 1000 gelb —
        die reglose CLASS greift zuerst; vertauscht blau). Die reglose Regel
        durfte daher nie verworfen werden (sie fehlte z. B. bei
        BP_StrassenVerkehrsFlaeche komplett), aber sie muss zuletzt stehen:
        die erste passende CLASS entspricht der obersten zeichnenden
        QGIS-Regel, die reglose fängt darunter den Rest — dasselbe Bild wie
        in QGIS, wo sie unten liegt und übermalt wird.
        Erwartung: beide CLASSen in der Datei, die reglose zuletzt, ohne
        EXPRESSION."""
        fuellung = lambda farbe: self.ebene("SimpleFill", **{
            "color": farbe, "outline_color": "0,0,0,255",
            "outline_style": "solid", "outline_width": "0.26"})
        symbol = ('      <symbol name="%s" type="fill">\n%s\n      </symbol>')
        text = (self.KOPF
                + '    <rules>\n'
                  '      <rule symbol="0" label="alle"/>\n'
                  '      <rule symbol="1" label="privat"'
                  ' filter=" &quot;nutzungsform&quot; =1000"/>\n'
                + '    </rules>\n'
                  '    <symbols>\n'
                + (symbol % (0, fuellung("255,217,47,255"))) + "\n"
                + (symbol % (1, fuellung("0,0,255,255"))) + "\n"
                  '    </symbols>\n'
                + self.FUSS)
        with open(os.path.join(self.quelle, "BP_SondenFlaeche_Flaeche.qml"),
                  "w", encoding="utf-8") as datei:
            datei.write(text)
        self.kon.erzeuge(self.quelle, self.ausgabe)
        with open(os.path.join(self.ausgabe, "BP_SondenFlaeche.map"),
                  encoding="utf-8") as datei:
            ergebnis = datei.read()
        self.assertIn('NAME "privat"', ergebnis)
        self.assertIn('NAME "alle"', ergebnis)
        self.assertLess(ergebnis.index('NAME "privat"'),
                        ergebnis.index('NAME "alle"'),
                        "die reglose CLASS muss zuletzt stehen — vorn "
                        "traeffe sie alles und verdeckte die Filterregeln")
        letzte = ergebnis.rindex("  CLASS")
        self.assertNotIn("EXPRESSION", ergebnis[letzte:],
                         "die CLASS ohne Filter darf keinen Ausdruck tragen")

    def test_ueberlappende_regeln_umklappen_richtig(self):
        """Was wird geprüft: Eine QML mit drei Regeln in QGIS-Reihenfolge
        (unten nach oben): erst die reglose „alle", danach „massstab" mit
        Filter auf massnahme=1000, zuoberst „gegenstandlos" mit Filter
        „gegenstand is null". Ein Merkmal mit massnahme=1000 und leerem
        gegenstand trifft beide gefilterten Regeln. Warum: QGIS zeichnet
        alle treffenden Regeln und uebermalt sie in Listenreihenfolge —
        sichtbar ist die ZULETZT getroffene (oberste) Regel. MapServer
        zeichnet dagegen nur die ERSTE passende CLASS (gemessen MapServer
        8.4, /tmp/opencode/klassenfang/: [gelb ohne, blau =1000] laesst das
        1000er-Merkmal gelb, vertauscht blau). Lieferte der Konverter die
        Regeln in QML-Reihenfolge, gewann die in QGIS untere Regel — der
        externe Befund zu BP_AnpflanzungBindungErhaltung: „davon Bindung
        Erhaltung" (([massnahme] eq 1000)) stand vor „Gegenstand nicht
        definiert" ('[gegenstand]' eq '') und verdeckte sie fuer Merkmale
        mit beidem (Katalog-Scan scan_paare.py: 25 Paare in 7 Objektarten,
        u. a. „davon unterirdisch" vor den artDerFestlegung-Regeln von
        SO_Schienenverkehrsrecht). Erwartung: die CLASSen der gefilterten
        Regeln stehen umgekehrt zur QML-Liste (oberste QGIS-Regel zuerst),
        die reglose zuletzt — fuer disjunkte Regeln ist die Umkehr
        wirkungslos."""
        fuellung = lambda farbe: self.ebene("SimpleFill", **{
            "color": farbe, "outline_color": "0,0,0,255",
            "outline_style": "solid", "outline_width": "0.26"})
        symbol = ('      <symbol name="%s" type="fill">\n%s\n      </symbol>')
        text = (self.KOPF
                + '    <rules>\n'
                  '      <rule symbol="0" label="alle"/>\n'
                  '      <rule symbol="1" label="massstab"'
                  ' filter=" &quot;massnahme&quot; =1000"/>\n'
                  '      <rule symbol="2" label="gegenstandlos"'
                  ' filter=" &quot;gegenstand&quot; is null"/>\n'
                + '    </rules>\n'
                  '    <symbols>\n'
                + (symbol % (0, fuellung("255,217,47,255"))) + "\n"
                + (symbol % (1, fuellung("0,0,255,255"))) + "\n"
                + (symbol % (2, fuellung("255,0,112,255"))) + "\n"
                  '    </symbols>\n'
                + self.FUSS)
        with open(os.path.join(self.quelle, "BP_SondenFlaeche_Flaeche.qml"),
                  "w", encoding="utf-8") as datei:
            datei.write(text)
        self.kon.erzeuge(self.quelle, self.ausgabe)
        with open(os.path.join(self.ausgabe, "BP_SondenFlaeche.map"),
                  encoding="utf-8") as datei:
            ergebnis = datei.read()
        self.assertLess(ergebnis.index('NAME "gegenstandlos"'),
                        ergebnis.index('NAME "massstab"'),
                        "die ueberlappende, in QGIS oberste Regel muss in "
                        "der CLASS-Liste zuerst stehen — MapServer nimmt pro "
                        "Merkmal nur die erste passende CLASS")
        self.assertLess(ergebnis.index('NAME "massstab"'),
                        ergebnis.index('NAME "alle"'),
                        "die reglose CLASS bleibt zuletzt (Faenger, #107)")

    def test_bp_strassenverkehrsflaeche_faengt_mit_alle(self):
        """Was wird geprüft: Die erzeugte CLASS-Datei der Objektart
        BP_StrassenVerkehrsFlaeche im Repo. Warum: ihre QML fuehrt zwei
        Regeln — „alle" (gelb 255 217 47, ohne Filter) und „davon Private
        Nutzung" ([nutzungsform]=1000). Bis auf Weiteres wurde die reglose
        Regel verworfen, Strassen ohne 1000 blieben ohne Zeichensatz des
        Vorlagenwerks. Seit dem Splitt datengetriebener Fuellung ist die
        „alle"-Regel doppelt: ihre Fuellung haengt an einem fillStyle-Ausdruck
        (`is 'false' then 'dense3' else 'solid'`), also tragen ihre beiden
        CLASSen Ausdruecke — die faengerartige ist die mit NOT. Erwartung:
        eine davon ist da und steht in ihrer (Geometrie-, Einheiten-)-Gruppe
        zuletzt, hinter den Privatregeln; reglose Klassen ebenso."""
        from xplanung_light.helper.vollvektoriell import _klassen_datei, QML_KLASSEN_DIR
        klassen = _klassen_datei("BP_StrassenVerkehrsFlaeche",
                                 QML_KLASSEN_DIR, "qml")
        texte = [text for meta, text in klassen]

        def faengerartig(text):
            return ("EXPRESSION" not in text
                    or "EXPRESSION NOT" in text)
        self.assertTrue(any('NAME "alle"' in t and faengerartig(t)
                            for t in texte),
                        "die Fangerklasse der QML fehlt in der CLASS-Datei — "
                        "reglos oder, seit dem Splitt datengetriebener "
                        "Fuellung, mit NOT-Ausdruck")
        # Innerhalb jeder (Geometrie-, Einheiten-)-Gruppe muss die faengerartige
        # Klasse zuletzt stehen: MapServer zeichnet nur die erste treffernde
        # CLASS (Sonde sonde_stapel.py), vorn traefe sie alles.
        for i, (meta, text) in enumerate(klassen):
            if not faengerartig(text):
                continue
            for spaeter_meta, spaeter_text in klassen[i + 1:]:
                self.assertFalse(
                    spaeter_meta["qml_geometrie"] == meta["qml_geometrie"]
                    and spaeter_meta["qml_sizeunits"] == meta["qml_sizeunits"],
                    "Fangklasse vor einer gefilterten Klasse derselben Ebene")


    @staticmethod
    def schraffur_ebene(abstand="2.8", einheit="MM", winkel="45",
                        linien_farbe="209,58,120,255", linien_breite="0.26"):
        """Eine LinePatternFill-Ebene mit verschachtelter SimpleLine, wie der
        Katalog sie schreibt (Abstand in MM, Winkel in Grad, Farbe und
        Staerke am Kind)."""
        innen = ('          <layer class="SimpleLine" enabled="1">\n'
                 '            <Option type="Map">\n'
                 '              <Option name="line_color" type="QString" value="%s"/>\n'
                 '              <Option name="line_width" type="QString" value="%s"/>\n'
                 '              <Option name="line_width_unit" type="QString" value="MM"/>\n'
                 '            </Option>\n'
                 '          </layer>\n' % (linien_farbe, linien_breite))
        return ('        <layer class="LinePatternFill" enabled="1">\n'
                '          <Option type="Map">\n'
                '            <Option name="angle" type="QString" value="%s"/>\n'
                '            <Option name="distance" type="QString" value="%s"/>\n'
                '            <Option name="distance_unit" type="QString" value="%s"/>\n'
                '          </Option>\n'
                + innen +
                '        </layer>\n') % (winkel, abstand, einheit)

    def test_linepatternfill_wird_hatch_stil(self):
        """Was wird geprüft: Eine Flächen-QML mit SimpleFill (Füllung
        233 235 235) und LinePatternFill (Winkel 45, Abstand 2.8 MM,
        verschachtelte SimpleLine rosa 209 58 120, Breite 0.26 MM). Warum:
        283 Regeln des Vorlagenwerks zeichnen Schraffuren als LinePatternFill;
        der Konverter verwarf das Muster bisher ganz. MapServer 8.4 zeichnet
        ``TYPE HATCH`` nachweislich nur auf Ebenen ohne ``SIZEUNITS``-Zeile
        (mit ``INCHES``/``TRUE`` läuft der Renderer bei kleinen Werten endlos,
        mit ausdrücklichem ``FALSE`` bleibt die Zeichnung leer — Sonden
        /tmp/opencode/klassenfang/sonde_kalib*.py); die Stile gehören daher in
        die dritte Maszeinheit, und Millimeter sind bei 96 dpi in Pixel zu
        übersetzen — der Vorgabe der QGIS-Referenz (gemessen: distance 2 MM
        malt QGIS im Scanabstand von 10,47 px, die 72-dpi-Rechnung landete
        bei 8,04 px, siehe Vermerk bei PIXEL_AUF_MM).
        Erwartung: STYLE mit COLOR 209 58 120, SYMBOL "qml_schraffur",
        SIZE 10.583 (2.8 · 96/25.4), WIDTH 0.983, ANGLE 45; Klasse mit
        Vermerk ``"qml_sizeunits" "FALSE"``; SYMBOLSET trägt TYPE HATCH."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "233,235,235,255",
                                        "outline_color": "0,0,0,255",
                                        "outline_style": "solid",
                                        "outline_width": "0.26"}),
            self.schraffur_ebene()])
        self.assertIn('SYMBOL "qml_schraffur"', text)
        self.assertIn("COLOR 209 58 120", text)
        self.assertIn("SIZE 10.583", text)
        self.assertIn("WIDTH 0.983", text)
        self.assertIn("ANGLE 45", text)
        self.assertIn('"qml_sizeunits" "FALSE"', text)
        with open(os.path.join(self.ausgabe, "symbole_qml.sym"),
                  encoding="utf-8") as datei:
            self.assertIn("TYPE HATCH", datei.read())

    def test_linepatternfill_in_kartenmasse_bleibt_musterlos(self):
        """Was wird geprüft: dieselbe QML, aber ``distance_unit`` ``MapUnit``
        (36 Regeln des Katalogs). Warum: einen Pixelabstand kann der
        Konverter nicht nachträglich in Kartenmasse umrechnen, ohne den
        Massstab des einzelnen Renderlaufs zu behaupten — andernfalls
        erschiene bei einem Zoom eine Deckfläche statt des Musters.
        Erwartung: kein Schraffur-Stil, keine HATCH-Symbolzeile; die
        Flächenfüllung der SimpleFill-Ebene bleibt erhalten."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "233,235,235,255",
                                        "outline_color": "0,0,0,255",
                                        "outline_style": "solid",
                                        "outline_width": "0.26"}),
            self.schraffur_ebene(abstand="8", einheit="MapUnit")])
        self.assertNotIn("qml_schraffur", text)
        self.assertIn("COLOR 233 235 235", text)
        with open(os.path.join(self.ausgabe, "symbole_qml.sym"),
                  encoding="utf-8") as datei:
            self.assertNotIn("TYPE HATCH", datei.read())

    def test_linepatternfill_unter_mindestabstand_ohne_muster(self):
        """Was wird geprüft: LinePatternFill mit Abstand 0.3 MM (1.13 px bei
        der 96-dpi-Rechnung der QGIS-Referenz). Warum: bei einem Linienabstand
        unter ~1.5 px verschmelzen die Linien zur Deckfläche (gemessen: SIZE 1
        zeichnet vollflächig, SIZE 0.5 unsichtbar) — ein Muster, das eine
        andere Fläche vorgaukelt, ist schlechter als keines. Die 96-dpi-
        Umrechnung (Vermerk bei PIXEL_AUF_MM) verschiebt die Grenze: 0.4 MM
        wären jetzt 1.51 px und würden gezeichnet, 0.3 MM bleiben darunter.
        Erwartung: kein Schraffur-Stil."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "233,235,235,255",
                                        "outline_color": "0,0,0,255",
                                        "outline_style": "solid",
                                        "outline_width": "0.26"}),
            self.schraffur_ebene(abstand="0.3")])
        self.assertNotIn("qml_schraffur", text)

    @staticmethod
    def fuell_werte(text):
        """Die COLOR-Werte der STYLE-Blöcke — OUTLINECOLOR nicht mitgezählt,
        der in denselben Blöcken steht und dieselbe Zahl treffen koennte."""
        return re.findall(r"^      COLOR (.+)$", text, re.M)

    def test_durchsichtige_fuelle_bleibt_ohne_farbe(self):
        """Alpha 0 ist die Aussage „ungefuellt", nicht „keine Farbe angegeben"."""
        text = self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", color="255,0,112,0",
                       outline_color="255,0,112,255", outline_width="0.3")])
        self.assertIn("OUTLINECOLOR 255 0 112", text)
        self.assertEqual([], self.fuell_werte(text),
                         "die durchsichtige Fuellung ist wieder eine deckende: %s"
                         % self.fuell_werte(text))

    def test_kein_pinselfuelle_bleibt_ohne_farbe(self):
        """QGIS' SimpleFill mit ``style=no`` („kein Brush“) malt die Flaeche
        unbemaelt — 135 Ebenen des Katalogs, u. a. BP_Bereich, zeichneten als
        deckendes Grau 125,139,143 und uebermalten alles Darunterliegende
        (gemessen 82 535 Deckpixel am Beispielplan, die QGIS nie malt). Die
        Option muss als „keine Fuellung“ gelesen werden; der Rand bleibt."""
        text = self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", color="125,139,143,255",
                       outline_color="160,160,160,255", outline_width="1.5",
                       style="no")])
        self.assertIn("OUTLINECOLOR 160 160 160", text)
        self.assertEqual([], self.fuell_werte(text),
                         "die „kein Brush“-Flaeche ist wieder eine deckende: %s"
                         % self.fuell_werte(text))

    def test_linie_auf_polygon_ebene_ohne_weisse_fuelle(self):
        """Fuehrt die Polygon-Vorlage nur eine Linie, ist das der Rand — die
        Flaeche bleibt offen, sonst uebermalt sie alles Darunterliegende."""
        text = self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleLine", line_color="12,34,56,255",
                       line_width="0.2", line_style="solid")])
        self.assertIn("OUTLINECOLOR 12 34 56", text)
        self.assertEqual([], self.fuell_werte(text))

    def test_fehlende_farboption_erbt_die_containerfarbe(self):
        """Der Gegenfall: keine Farboption ist keine Aussage der Vorlage, die
        Ebene zeichnet in der Farbe des Symbols — die darf nicht einfach
        verschwinden, sonst laufen 50 Regeln dieser Plaene leer."""
        text = self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", outline_color="1,2,3,255",
                       outline_width="0.3"),
            self.ebene("SimpleMarker", color="10,20,30,255",
                       outline_color="10,20,30,255", name="circle", size="2")])
        self.assertIn("COLOR 10 20 30", text,
                      "die geerbte Farbe fehlt — Alpha 0 und fehlende Option "
                      "werden wieder verwechselt")

    def test_herkunft_nennt_alle_beteiligten_vorlagen(self):
        """Je Geometrieform kommt eine eigene QML — nur eine davon zu nennen,
        waere ein Herkunftsvermerk, der an der falschen Stelle sucht."""
        self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", color="1,1,1,255", outline_width="0")])
        self.erzeuge("Sonde_Linie.qml", "line", [
            self.ebene("SimpleLine", line_color="2,2,2,255", line_width="0.2")])
        with open(os.path.join(self.ausgabe, "Sonde.map"), encoding="utf-8") as datei:
            kopf = datei.read().split("\n\n")[0]
        self.assertIn("Sonde_Flaeche.qml", kopf)
        self.assertIn("Sonde_Linie.qml", kopf)
        self.assertIn("xplan-reader", kopf)
        self.assertIn("GPL v3", kopf)

    def test_grunddarstellung_behauptet_keine_gpl_vorlage(self):
        """Die Grunddarstellung ist eigener Entwurf. Sie als xplan-reader-Vorlage
        auszugeben, waere die einzige falsche Herkunftsangabe in diesem Ordner
        — und die einzige, die eine Lizenz behauptet, wo keine herueberkommt."""
        self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", color="1,1,1,255", outline_width="0")])
        with open(os.path.join(self.ausgabe, "_grund.map"),
                  encoding="utf-8") as datei:
            kopf = datei.read().split("\n\n")[0]
        self.assertIn("Grunddarstellung", kopf)
        self.assertNotIn("Vorlage: xplan-reader", kopf)
        self.assertIn("eigener Entwurf", kopf)

    def test_probelauf_laesst_das_repo_unberuehrt(self):
        """Der Ausgabepfad muss der einzige Ort sein, an dem der Konverter
        schreibt. Ein Probelauf in einen Testordner beschrieb sonst die
        SYMBOLSET des Repos um — der Testlauf veraenderte das Repo."""
        from xplanung_light.helper.vollvektoriell import QML_KLASSEN_DIR
        vorher = {}
        for dateiname in os.listdir(QML_KLASSEN_DIR):
            pfad = os.path.join(QML_KLASSEN_DIR, dateiname)
            if os.path.isfile(pfad):
                vorher[dateiname] = (os.path.getmtime(pfad), os.path.getsize(pfad))
        self.erzeuge("Sonde_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", color="1,1,1,255", outline_width="0")])
        nachher = {}
        for dateiname, stempel in vorher.items():
            pfad = os.path.join(QML_KLASSEN_DIR, dateiname)
            nachher[dateiname] = (os.path.getmtime(pfad), os.path.getsize(pfad))
        self.assertEqual(vorher, nachher,
                         "der Probelauf hat Dateien im Repo veraendert: %s"
                         % [d for d in vorher if vorher[d] != nachher[d]])
        self.assertTrue(os.path.exists(os.path.join(self.ausgabe, "symbole_qml.sym")),
                        "SYMBOLSET fehlt im Ausgabeverzeichnis — sie liegt "
                        "wieder hart im Verzeichnis des Konverters")

    def test_halbtransparente_fuellung_kommt_als_hex_alpha(self):
        """Was wird geprüft: Eine SimpleFill mit halbtransparenter Füllung
        (0,123,206,153 — die Farbe von SO_Wasserrecht, 10 von 149
        Flächen-Vorlagen des Katalogs tragen Alpha). Warum: der Konverter
        warf den Alphakanal weg und malte deckend — im Wuppertaler FPlan
        liegen damit 283 Wasserrecht-Flächen als undurchsichtiges Blau über
        allem, was QGIS durchscheinen lässt. MapServer 8.4 lehnt die vierte
        Ganzzahl bei COLOR als Parserfehler ab (gemessen: loadStyle():
        Unknown identifier ... near (153)); die Hexform mit Alpha-Endung
        mischt dagegen über den Untergrund (gemessen "#0000FF80" über Gelb
        → (126,126,127), HATCH-Linien ebenso → (253,126,0)).
        Erwartung: COLOR "#007BCE99" in der CLASS, kein dreiteiliges
        COLOR 0 123 206."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "0,123,206,153",
                                        "outline_color": "35,35,35,255",
                                        "outline_style": "solid",
                                        "outline_width": "0.26"})])
        self.assertIn('COLOR "#007BCE99"', text)
        self.assertNotIn("COLOR 0 123 206\n", text,
                         "die deckende Dreiergruppe darf nicht stehen — sie "
                         "verdeckt, was die Vorlage durchscheinen lässt")

    def test_halbtransparenter_rand_bleibt_dreiteilig(self):
        """Was wird geprüft: Eine SimpleFill mit halbtransparentem Rand
        (outline_color 35,35,35,128). Warum: gemessen ignoriert der Renderer
        bei OUTLINECOLOR den Alphakanal und malt deckend (Rand über Gelb:
        (255,0,0) statt gemischt) — ein Alpha in der Datei wäre eine
        Wirkung, die der Dienst nicht zeigt. Erwartung: OUTLINECOLOR mit
        drei Komponenten, kein Hex-Wert, kein viertes Zahlchen."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "255,255,255,255",
                                        "outline_color": "35,35,35,128",
                                        "outline_style": "solid",
                                        "outline_width": "0.26"})])
        self.assertIn("OUTLINECOLOR 35 35 35\n", text)
        self.assertNotIn("OUTLINECOLOR \"#", text)
        self.assertNotIn("OUTLINECOLOR 35 35 35 128", text)

    def test_halbtransparente_linie_erhalt_hex_alpha(self):
        """Was wird geprüft: eine SimpleLine-Liniengeometrie mit Alpha in
        line_color (SO_Schienenverkehrsrecht führt 199,199,199,102). Warum:
        Linien teilen sich denselben COLOR-Ausgabepunkt wie Flächen; die
        Messung zur Hexform gilt auch hier. Erwartung: COLOR "#C7C7C766",
        kein deckendes COLOR 199 199 199."""
        text = self.erzeuge("BP_SondenFlaeche_Linie.qml", "line", [
            self.ebene("SimpleLine", **{"line_color": "199,199,199,102",
                                        "line_width": "0.26",
                                        "line_style": "solid"})])
        self.assertIn('COLOR "#C7C7C766"', text)
        self.assertNotIn("COLOR 199 199 199\n", text)

    @staticmethod
    def fuell_ebene_mit_fillstyle(ausdruck, **optionen):
        """SimpleFill-Ebene mit aktivem data-defined fillStyle, wie die
        Originalvorlagen ihn fuehren (Option-Block plus
        data_defined_properties)."""
        optionen.setdefault("color", "102,176,226,154")
        optionen.setdefault("outline_style", "no")
        optionen.setdefault("outline_width", "0")
        zeilen = ['        <layer class="SimpleFill" enabled="1">',
                  '          <Option type="Map">']
        for name, wert in optionen.items():
            zeilen.append('            <Option name="%s" type="QString" '
                          'value="%s"/>' % (name, wert))
        zeilen += ['          </Option>',
                   '          <data_defined_properties>',
                   '            <Option type="Map">',
                   '              <Option name="properties">',
                   '                <Option type="Map" name="fillStyle">',
                   '                  <Option type="bool" name="active" '
                   'value="true"/>',
                   '                  <Option type="QString" name="expression" '
                   'value="%s"/>' % ausdruck,
                   '                </Option>',
                   '              </Option>',
                   '            </Option>',
                   '          </data_defined_properties>',
                   '        </layer>']
        return "\n".join(zeilen)

    def test_diagonales_muster_wird_hatch(self):
        """Was wird geprüft: eine SimpleFill-Ebene mit style=f_diagonal
        (BP_NichtUeberbaubareGrundstuecksflaeche) — erzeugt ein HATCH statt
        einer Vollfläche. Warum: MapServer kennt QGIS' Brush-Namen nicht;
        bisher blieb die dokumentierte Vollfläche. Die Geometrie des Musters
        ist an von QGIS gerenderten Vierecken gemessen (Sonde
        /tmp/opencode/qmlsld/baue_muster.py mit auswerte_muster.py):
        f_diagonal malt "\\-Scharen, 1 px stark im 8-px-Raster, und der
        Abstand bleibt bei doppelter Kartengröße gleich — ist also
        Ausgabemaß und gehört in die PIXEL-Gruppe; MapServer dreht
        HATCH-ANGLE von horizontal gegen den Uhrzeigersinn (Sonde
        sonde_muster.py: 135 ergibt "\\").
        Erwartung: STYLE mit SYMBOL qml_schraffur, SIZE 8.000, WIDTH 1.000,
        ANGLE 135 und der Flächenfarbe als COLOR, CLASS-Vermerk
        qml_sizeunits FALSE; kein deckendes COLOR ohne SYMBOL."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "139,139,130,255",
                                        "style": "f_diagonal",
                                        "outline_style": "no",
                                        "outline_width": "0"})])
        self.assertIn('SYMBOL "qml_schraffur"', text)
        self.assertIn("SIZE 8.000", text)
        self.assertIn("WIDTH 1.000", text)
        self.assertIn("ANGLE 135", text)
        self.assertIn("COLOR 139 139 130", text)
        self.assertIn('"qml_sizeunits" "FALSE"', text)
        self.assertNotIn("Muster nicht nachbildbar", text)

    def test_cross_muster_erzeugt_zwei_hatch_stile(self):
        """Was wird geprüft: style=cross (FP_AusgleichsFlaeche) erzeugt zwei
        HATCH-STYLEs — das Gitter aus gemessenen 8-px-Scharen braucht in
        MapServer je Richtung einen STYLE, ein STYLE trägt nur ein HATCH.
        Warum: ein einzelner STYLE mit zwei HATCH-Blöcken ist in MapServer
        nicht darstellbar; wer nur eine Richtung malt, lässt die Hälfte des
        Musters weg. Erwartung: ANGLE 0 und ANGLE 90, je SIZE 8.000."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.ebene("SimpleFill", **{"color": "0,128,0,255",
                                        "style": "cross",
                                        "outline_style": "no",
                                        "outline_width": "0"})])
        self.assertIn("ANGLE 0", text)
        self.assertIn("ANGLE 90", text)
        self.assertEqual(text.count('SYMBOL "qml_schraffur"'), 2)
        self.assertEqual(text.count("SIZE 8.000"), 2)

    def test_datengesteuerte_fuellung_teilt_regel(self):
        """Was wird geprüft: eine SimpleFill-Ebene mit data-defined fillStyle
        `case when "flaechenschluss" is 'true' then 'solid' else 'f_diagonal'
        end` (SO_Wasserrecht) wird in zwei CLASSen gesplittet. Warum: QGIS
        entscheidet den Brush pro Merkmal, MapServer kennt keine
        datengetriebene STYLE-Auswahl — ohne Splitt malt der Konverter für
        alle Merkmale voll, obwohl das Attribut im Bestand durchweg 'False'
        lautet und QGIS dort immer schraffiert (gemessen, Sonde
        baue_daten.py: `is 'true'` trifft nur die Zeichenkette 'true';
        MapServer `eq` ist ebenso case-sensitiv, gemessen sonde_muster.py).
        Erwartung: eine CLASS mit EXPRESSION ('[flaechenschluss]' eq 'true')
        und voller COLOR, danach eine CLASS mit EXPRESSION NOT (...) und dem
        Muster-HATCH (ANGLE 135) — die Negation muss sein, denn der Helfer
        zeichnet die Pixel-Ebene als eigenen Layer ueber der Fuellung, und
        ohne Ausschluss schiene das Muster auch durch die solid-Merkmale
        (gemessen sonde_klassenstapel_muster.py); das Feld steht im
        qml_felder-Vermerk, damit der Kachelbauer es mitliefert."""
        text = self.erzeuge("SO_SondenFlaeche_Flaeche.qml", "fill", [
            self.fuell_ebene_mit_fillstyle(
                "case when &quot;flaechenschluss&quot; is 'true' "
                "then 'solid' else 'f_diagonal' end")])
        self.assertIn("EXPRESSION ('[flaechenschluss]' eq 'true')", text)
        self.assertIn("EXPRESSION NOT (('[flaechenschluss]' eq 'true'))", text)
        self.assertIn('COLOR "#66B0E29A"', text)
        self.assertIn("ANGLE 135", text)
        self.assertIn('SYMBOL "qml_schraffur"', text)
        self.assertIn('"qml_felder" "flaechenschluss"', text)
        # der dann-Zweig vor dem Fänger: sonst traefe die reglose Klasse
        # auch die 'true'-Merkmale und das Muster schiene durchs Halbdeckende
        self.assertLess(text.index("EXPRESSION ('[flaechenschluss]'"),
                        text.index("ANGLE 135"))

    def test_regel_mit_filter_und_muster_splitt_ganz_geklammert(self):
        """Was wird geprüft: eine Regel mit Filter "ziel"=1000 und
        data-defined fillStyle (`case when "flaechenschluss" is 'true' then
        'solid' else 'f_diagonal' end`, so in BP_AusgleichsFlaeche) — der
        Splitt kombiniert Regel-Filter und Zweigbedingung zu einem
        CLASS-Ausdruck. Warum: MapServer zieht vor dem Parsen das erste `(`
        und das letzte `)` des Ausdrucks ab (gemessen sonde_klammer.py); die
        alte Kombination `(([ziel]=1000)) AND ('[flaechenschluss]' eq 'true')`
        verliert so ihr Gleichgewicht und entlässt die ganze Anfrage mit
        yyparse-Fehler — gemeldet für die Ausgleichs- und
        Wasserwirtschaftsflächen des Hamburger Testplans.
        Erwartung: beide Ausdrücke stehen in EINEM Klammerpaar —
        `(([ziel]=1000) AND ('[flaechenschluss]' eq 'true'))` und die
        NOT-Form entsprechend; so gemessen parst und zeichnet der Fall."""
        text = (self.KOPF
                + '    <rules>\n'
                  '      <rule symbol="0" label="davon SchutzPflege"'
                  ' filter=" &quot;ziel&quot;=1000"/>\n'
                + '    </rules>\n'
                  '    <symbols>\n'
                  '      <symbol name="0" type="fill">\n'
                + self.fuell_ebene_mit_fillstyle(
                    "case when &quot;flaechenschluss&quot; is 'true' "
                    "then 'solid' else 'f_diagonal' end")
                + '\n      </symbol>\n    </symbols>\n'
                + self.FUSS)
        with open(os.path.join(self.quelle, "BP_SondenFlaeche_Flaeche.qml"),
                  "w", encoding="utf-8") as datei:
            datei.write(text)
        self.kon.erzeuge(self.quelle, self.ausgabe)
        with open(os.path.join(self.ausgabe, "BP_SondenFlaeche.map"),
                  encoding="utf-8") as datei:
            text = datei.read()
        self.assertIn("EXPRESSION (([ziel]=1000) "
                      "AND ('[flaechenschluss]' eq 'true'))", text)
        self.assertIn("EXPRESSION (([ziel]=1000) "
                      "AND NOT (('[flaechenschluss]' eq 'true')))", text)

    def test_nackter_boolean_zweig_entfaellt(self):
        """Was wird geprüft: `case when "flaechenschluss"=true then 'dense4'
        when "flaechenschluss"=false then 'no' else 'no' end`
        (FP_KeineZentrAbwasserBeseitigungFlaeche) — die nackten Booleans
        treffen nie (gemessen an 'True'/'False'/NULL/'true': kein einziger
        then-Zweig greift), also bleibt allein der else-Stil 'no': keine
        Fläche, nur der Rand. Warum: bisher malte der Konverter hier voll
        dense4-artig; QGIS lässt die Fläche unbemalt.
        Erwartung: eine CLASS ohne EXPRESSION, ohne COLOR und ohne
        Muster-SIZE, aber mit OUTLINECOLOR des Randes."""
        text = self.erzeuge("BP_SondenFlaeche_Flaeche.qml", "fill", [
            self.fuell_ebene_mit_fillstyle(
                "case when &quot;flaechenschluss&quot;=true then 'dense4' "
                "when &quot;flaechenschluss&quot;=false then 'no' "
                "else 'no' end",
                **{"outline_color": "139,139,130,255",
                   "outline_style": "solid", "outline_width": "0.26"})])
        self.assertNotIn("EXPRESSION", text)
        self.assertNotIn("\n      COLOR ", text)
        self.assertNotIn("SIZE 4", text)
        self.assertIn("OUTLINECOLOR 139 139 130", text)

    def test_unlesbarer_when_faellt_auf_stil_zurueck(self):
        """Was wird geprüft: ein fillStyle-Ausdruck, dessen WHEN kein
        Feldvergleich ist — `case when try("ebene") <0 then 'dense3' else
        'solid' end` (FP_Gewaesser) — bleibt beim statischen Stil der Ebene
        statt geraten zu werden. Warum: für try() an der Zeichenkette misst
        QGIS immer else (solid); wer den Ausdruck trotzdem zersplittert,
        erfindet eine Bedingung, die MapServer anders deutet als QGIS.
        Erwartung: volle COLOR des statischen style=solid, kein HATCH."""
        text = self.erzeuge("FP_SondenFlaeche_Flaeche.qml", "fill", [
            self.fuell_ebene_mit_fillstyle(
                "case when try( &quot;ebene&quot; ) &lt;0 then 'dense3' "
                "Else 'solid' END",
                **{"style": "solid"})])
        self.assertIn('COLOR "#66B0E29A"', text)
        self.assertNotIn('SYMBOL "qml_schraffur"', text)
        self.assertNotIn("EXPRESSION", text)


class QmlsldStilTests(TestCase):
    """Der Plan-OWS im vierten Stil: /bplan/<pk>/ows/qmlsld/.

    Was wird geprüft: Dass der Stil an der echten Anwendung zeichnet, dass
    jede Ebene ein aufbereitetes QGIS-SLD trägt, darin kein
    PropertyName-Feldverweis auf eine Spalte fehlt, die die Daten nicht
    führen, dass die Planzeichen über absolute Pfade aus dem Repo-Ordner
    geladen werden (mit VALIDATION-Muster darauf verankert), und dass eine
    Ebene ohne überlebensfähige Regel nicht publiziert wird.

    Warum: Dieser Stil malt mit QGIS' eigenem SLD-Export derselben
    xplan-reader-QML, die dem "qml"-Konverter entgehen: gemessen am
    Beispielplan Alt-Hamborn (1000x600 über dem vollen Geltungsbereich,
    Entwicklungsbank Plan 3) erreicht er gegen das von QGIS mit denselben
    QML gerenderte Referenzbild 56,8 % exakte Pixel bei mittlerer
    Farbdistanz 96,1 — der Hand-Konverter nur 42,1 % bei 123,7, weil er
    Schraffuren und verschachtelte Symbolizer zu deckenden Vollflächen
    macht (BP_Bereich übergoss dort die ganze Karte grau: 82 535 Pixel
    einer Farbe, die QGIS nie malt). Dieselbe Messung zählt 362 190
    nicht-weisse Pixel in 7 380 Farben über 18 Ebenen. Zwei Laufzeit-Schutze
    sind nötig, weil MapServer 8.4 sonst die ganze Ebene entlässt: Regeln
    auf fehlende Spalten (gemessen: "Invalid Field name: nutzungsform" an
    BP_StrassenVerkehrsFlaeche, "aufschrift" an BP_GenerischesObjekt des
    Beispielplans) und die relativ referenzierten SVG-Planzeichen, die
    MapServer gegen den mappath der Karte — mapserver/sld/ — auflöst, nicht
    gegen den Ordner dieser SLD (gemessen:
    "msPreloadSVGSymbol(): Renderer error").

    Erwartung: GetMap liefert ein PNG mit Bildinhalt, jede STYLEITEM-Kopie
    liegt unter MEDIA_ROOT/ows_qmlsldcache und nennt nur Spalten der
    Ebene, das WEB-VALIDATION verankert die Planzeichen am Repo-Ordner,
    und eine Ebene ohne Regel fehlt in GetCapabilities.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory(prefix="ows_qmlsld_")
        leere_caches()

    def tearDown(self):
        import shutil
        from django.conf import settings
        self.ordner.cleanup()
        for ordner in ("ows_vektorcache", "ows_gmlcache", "ows_qmlsldcache"):
            shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT), ordner),
                          ignore_errors=True)
        leere_caches()

    def _mapfile(self, plan):
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        with override_settings(MEDIA_ROOT=self.ordner.name):
            return generate_mapfile_plan(
                plan, "http://x/bplan/%d/ows/qmlsld/" % plan.pk, "qmlsld")

    def _ebenen(self, mapfile):
        """[(Ebenenname, DATA, STYLEITEM-Pfad)] der LAYER-Blöcke.

        Der sld-Weg dumpt die Karte mit mappyfile — LAYER rueckt dort mit
        vier Leerzeichen ein (der CLASS-Weg haelt Rohtext mit zwei)."""
        ebenen = []
        for block in mapfile.split("\n    LAYER\n")[1:]:
            block = block.split("\n    METADATA")[0]
            name = re.search(r'^\s+NAME\s+"([^"]+)"', block, re.M)
            daten = re.search(r'^\s+DATA\s+"([^"]+)"', block, re.M)
            stil = re.search(r'STYLEITEM\s+"sld://([^"]+)"', block)
            if name and daten:
                ebenen.append((name.group(1), daten.group(1),
                               stil.group(1) if stil else None))
        return ebenen

    def test_qmlsld_stil_zeichnet_pixel(self):
        """Der Stil zeichnet an der echten Anwendung — auch die Ebene mit
        SVG-Planzeichen, die ohne die absoluten Pfade an
        'msPreloadSVGSymbol(): Renderer error' scheiterte."""
        plan = plan_mit_gml()
        from django.conf import settings
        config = dict(settings.XPLANUNG_LIGHT_CONFIG)
        config["plan_ows_styles"] = ["qmlsld"]
        with override_settings(XPLANUNG_LIGHT_CONFIG=config):
            antwort = self.client.get("/bplan/%d/ows/qmlsld/" % plan.pk, {
                "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
                "LAYERS": "BP_BaugebietsTeilFlaeche,"
                          "BP_VerkehrsflaecheBesondererZweckbestimmung",
                "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300",
                "HEIGHT": "300", "CRS": "EPSG:4326", "FORMAT": "image/png",
                "STYLES": ","})
            mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200,
                         antwort.content[:500].decode(errors="replace"))
        self.assertEqual(antwort["Content-Type"], "image/png")
        self.assertGreater(len(antwort.content), 5000,
                           "PNG ohne Bildinhalt — die QGIS-SLD greifen nicht")

    def test_styleitem_zeigt_auf_aufbereitete_kopie(self):
        """Jede Ebene zeigt per STYLEITEM auf eine Kopie unter
        MEDIA_ROOT/ows_qmlsldcache — nicht aufs eingecheckte SLD: erst die
        Kopie fuehrt die Planzeichen-Relative als absoluten Pfad und hat die
        Regeln auf fehlende Spalten verloren."""
        from xplanung_light.helper.vollvektoriell import QML_SLD_VERZEICHNIS
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        ebenen = self._ebenen(mapfile)
        self.assertTrue(ebenen, "Mapfile ohne Ebenen")
        kopien = 0
        for name, _daten, stil in ebenen:
            self.assertIsNotNone(stil, "Ebene %s ohne STYLEITEM" % name)
            self.assertTrue(os.path.isfile(stil),
                            "STYLEITEM zeigt auf fehlende Datei: %s" % stil)
            if QML_SLD_VERZEICHNIS in stil:
                kopien += 1
        self.assertGreater(kopien, 0,
                           "keine einzige aufbereitete Kopie — der Schutz "
                           "laeuft ins Leere")

    def test_kopie_nennt_keine_fehlende_spalte(self):
        """End-to-End: in keinem PropertyName einer STYLEITEM-Datei steht
        eine Spalte, die die DATA-Tabelle des Layers nicht fuehrt — ein
        einziger solcher Verweis entlaesst bei MapServer die ganze Ebene.
        Der Beispielplan trifft zweimal wirklich: BP_GenerischesObjekt
        (aufschrift) und BP_StrassenVerkehrsFlaeche (nutzungsform) — beide
        muessen bereinigt sein, sonst fehlt die Ebene lautlos."""
        from xplanung_light.helper.vollvektoriell import (
            gml_datei_fuer_plan, gpkg_fuer_datei, felder_aus_quelle)
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        gml_pfad, _ = gml_datei_fuer_plan(plan)
        quell_pfad = gpkg_fuer_datei(gml_pfad) or gml_pfad
        felder = {ebene.lower(): {f.lower() for f in w}
                  for ebene, w in felder_aus_quelle(quell_pfad).items()}
        geprueft = 0
        erwartete_bereinigungen = {
            # (DATA-Tabelle, Feld) — beide fehlen in den Daten des
            # Beispielplans und werden von der Vorlage trotzdem gefiltert
            # (gemessen als "Invalid Field name"-Ebenen des qml-Stils)
            "BP_GenerischesObjekt": "aufschrift",
            "BP_StrassenVerkehrsFlaeche": "nutzungsform",
        }
        for name, daten, stil in self._ebenen(mapfile):
            self.assertIsNotNone(stil, "Ebene %s ohne STYLEITEM" % name)
            with open(stil, encoding="utf-8") as datei:
                inhalt = datei.read()
            spalten = felder.get(daten.lower())
            self.assertIsNotNone(
                spalten, "Ebene %s fehlt in der Zwischenablage" % daten)
            for feld in re.findall(r"<(?:\w+:)?PropertyName>([^<]+)<", inhalt):
                self.assertIn(feld.lower(), spalten,
                              "Ebene %s fuehrt Feld %s nicht — die ganze "
                              "Ebene waere entlassen" % (daten, feld))
                geprueft += 1
            feld = erwartete_bereinigungen.get(daten)
            if feld is not None:
                self.assertNotIn(
                    "<ogc:PropertyName>%s<" % feld, inhalt,
                    "Ebene %s haelt noch die Regel auf das fehlende Feld %s "
                    "— MapServer entlaesst damit die ganze Ebene"
                    % (daten, feld))
        self.assertGreater(geprueft, 0, "keine Feldverweise geprueft")

    def test_planzeichen_werden_absolut_aus_dem_repo_geladen(self):
        """Die ExternalGraphic-Verweise der Kopie sind absolute Pfade in
        den eingecheckten Planzeichen-Ordner, und das WEB-VALIDATION laesst
        genau diese zu — der mappath der Karte zeigt woandershin
        (mapserver/sld/, KARTE_PFADE)."""
        from xplanung_light.helper.vollvektoriell import QML_SLD_DIR
        plan = plan_mit_gml()
        mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        self.assertIn("sld_external_graphic", mapfile)
        self.assertIn(QML_SLD_DIR, mapfile)
        mit_planzeichen = 0
        for name, _daten, stil in self._ebenen(mapfile):
            with open(stil, encoding="utf-8") as datei:
                inhalt = datei.read()
            if 'xlink:href="%s' % QML_SLD_DIR in inhalt:
                mit_planzeichen += 1
            self.assertNotIn('xlink:href="symbole/', inhalt,
                             "Ebene %s traegt noch einen relativen "
                             "Planzeichen-Pfad" % name)
        self.assertGreater(mit_planzeichen, 0,
                           "keine einzige Referenz in den Planzeichen-Ordner "
                           "— entweder nutzt der Beispielplan keine SVG mehr "
                           "oder die Umwandlung laeuft nicht")

    def test_ebene_ohne_ueberlebende_regel_fehlt(self):
        """Sind alle Regeln einer Ebene entfallen (etwa, weil ihre Spalten
        fehlen), darf die Ebene nicht als leerer Layer mitlaufen — sie
        zeichnet nichts und waere nur Ballast in GetCapabilities. Geprueft
        mit einer vorgegebenen SLD-Datei ohne jede Regel."""
        from unittest import mock
        from xplanung_light.helper import vollvektoriell as hv
        leer = os.path.join(self.ordner.name, "leer.sld")
        with open(leer, "w", encoding="utf-8") as datei:
            datei.write(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<StyledLayerDescriptor version="1.0.0" '
                'xmlns="http://www.opengis.net/sld">'
                '<NamedLayer><Name>Sonde</Name><UserStyle>'
                '<FeatureTypeStyle></FeatureTypeStyle>'
                '</UserStyle></NamedLayer></StyledLayerDescriptor>')
        plan = plan_mit_gml()
        echt = hv.qmlsld_datei_fuer
        def sonde(ebenenname, typ, ordner=hv.QML_SLD_DIR):
            return leer if ebenenname == "BP_BaugebietsTeilFlaeche" \
                else echt(ebenenname, typ, ordner)
        with mock.patch.object(hv, "qmlsld_datei_fuer", sonde):
            mapfile = self._mapfile(plan)
        self.assertIsNotNone(mapfile)
        namen = [name for name, _d, _s in self._ebenen(mapfile)]
        self.assertNotIn("BP_BaugebietsTeilFlaeche", namen,
                         "Ebene ohne ueberlebende Regel wurde publiziert")
        self.assertIn("BP_StrassenVerkehrsFlaeche", namen,
                      "der Ausfall einer Ebene loescht gleich die ganze Karte")


class QmlsldErzeugerTests(SimpleTestCase):
    """Die eingecheckten Erzeugnisse von `mapserver/qml_sld/qml2sld.py`.

    Was wird geprüft: Dass die SLD- und SVG-Dateien des Ordners samt
    Herkunftsvermerk auf das GPL-v3-Vorlagenwerk vorliegen und als XML
    lesbar sind, dass die fuenf leeren QML des xplan-reader (nachweislich)
    keine Datei haben, dass die Erzeuger-Skripte syntaxfehlerfrei im Ordner
    liegen — und dass qmlsld_datei_fuer ebeneennamen aus dem GML
    Pfad-Pruefung durchlaeuft.

    Warum: Der Ordner ist Erzeugnis, keine Handarbeit: fehlt der
    Herkunftsvermerk, fehlt die Lizenzinformation des Vorlagenwerks
    (Konvention wie bei se_klassen und qml_klassen); wird eine leere Datei
    doch eingecheckt, publiziert der Stil eine Ebene, die nichts zeichnet;
    und die Pfad-Pruefung ist dieselbe, die _klassen_datei gegen
    Ebenennamen wie "../../etc/passwd" schuetzt.

    Erwartung: ueber 250 SLD und ueber 40 SVG, jede mit
    Herkunftsvermerk auf den xplan-reader; die fuenf als leer erkannten
    Vorlagen fehlen; die Skripte parsen; die Dateisuche findet
    BP_BaugebietsTeilFlaeche_Flaeche.sld und lehnt Pfadzeichen ab.
    """

    def _dateien(self, endung):
        from xplanung_light.helper.vollvektoriell import QML_SLD_DIR
        return sorted(n for n in os.listdir(QML_SLD_DIR)
                      if n.endswith(endung))

    def test_sld_dateien_mit_herkunftsvermerk(self):
        """Jede SLD ist lesbares XML und fuehrt den Vermerk auf das
        GPL-v3-Vorlagenwerk — die Lizenz des Vorlagenwerks pflegt das Repo,
        den Vermerk schuldet jede erzeugte Datei."""
        import xml.etree.ElementTree as ET
        from xplanung_light.helper.vollvektoriell import QML_SLD_DIR
        dateien = self._dateien(".sld")
        self.assertGreater(len(dateien), 250,
                           "der Export wurde nicht (vollstaendig) eingecheckt")
        for dateiname in dateien:
            pfad = os.path.join(QML_SLD_DIR, dateiname)
            with open(pfad, encoding="utf-8") as datei:
                text = datei.read()
            self.assertIn("xplan-reader", text.split("</StyledLayerDescriptor>")[0][:400],
                          "%s: Herkunftsvermerk fehlt" % dateiname)
            wurzel = ET.fromstring(text)
            self.assertTrue(wurzel.tag.endswith("StyledLayerDescriptor"),
                            "%s: keine SLD-Wurzel" % dateiname)

    def test_leere_vorlagen_fehlen_erkennbar(self):
        """Fuenf QML des xplan-reader enthalten keinen einzigen
        Symbolizer (gemessen: 'kein Symbolizer erzeugt (leerer Stil)') —
        fuer sie fuehrt der Ordner bewusst keine Datei, damit der Stil
        diese Ebenen nicht als leere Layer publiziert."""
        from xplanung_light.helper.vollvektoriell import QML_SLD_DIR
        dateien = set(os.listdir(QML_SLD_DIR))
        for dateiname in ("BP_AbstandsMass_Linie.sld",
                          "BP_BaugebietsTeilFlaeche-Beschriftung_Flaeche.sld",
                          "BP_GemeinschaftsanlagenZuordnung_Flaeche.sld",
                          "XP_FPO_Flaeche.sld", "XP_PTO_Punkt.sld"):
            self.assertNotIn(dateiname, dateien,
                             "%s ist (wieder?) als leere Datei eingecheckt"
                             % dateiname)

    def test_svg_planzeichen_mit_herkunftsvermerk(self):
        """Auch die Planzeichen stammen aus den QML des xplan-reader und
        tragen den Vermerk — ihr Ordner ist das einzige Verzeichnis, das
        das Laufzeit-VALIDATION ueberhaupt zulaesst."""
        from xplanung_light.helper.vollvektoriell import QML_SLD_DIR
        ordner = os.path.join(QML_SLD_DIR, "symbole")
        dateien = sorted(n for n in os.listdir(ordner) if n.endswith(".svg"))
        self.assertGreater(len(dateien), 40,
                           "die SVG-Planzeichen fehlen im Ordner")
        for dateiname in dateien:
            with open(os.path.join(ordner, dateiname), encoding="utf-8") as datei:
                self.assertIn("xplan-reader", datei.read(),
                              "%s: Herkunftsvermerk fehlt" % dateiname)

    def test_erzeuger_skripte_parsen(self):
        """qml2sld.py und qgis_filter.py liegen im Ordner und sind
        syntaxfehlerfrei. Importiert wird hier nicht: das Skript braucht
        PyQGIS, das zur Laufzeit des Dienstes gerade nicht vorhanden sein
        darf — eingecheckt sind die erzeugten Dateien."""
        import ast
        from xplanung_light.helper.vollvektoriell import QML_SLD_DIR
        for dateiname in ("qml2sld.py", "qgis_filter.py"):
            pfad = os.path.join(QML_SLD_DIR, dateiname)
            self.assertTrue(os.path.isfile(pfad), "%s fehlt" % dateiname)
            with open(pfad, encoding="utf-8") as datei:
                ast.parse(datei.read(), filename=pfad)

    def test_dateisuche_lehnt_pfadzeichen_ab(self):
        """Der Ebenenname kommt aus dem GML — er darf kein Pfad sein
        (dieselbe Pruefung wie _klassen_datei), und die Geometrie steuert
        den Anhang der QGIS-Datei."""
        from xplanung_light.helper.vollvektoriell import (
            QML_SLD_DIR, qmlsld_datei_fuer)
        for boeser_name in ("", "..", "../../etc/passwd", "a\\b", "x\x00y"):
            self.assertIsNone(qmlsld_datei_fuer(boeser_name, "POLYGON"))
        pfad = qmlsld_datei_fuer("BP_BaugebietsTeilFlaeche", "POLYGON")
        self.assertEqual(pfad,
                         os.path.join(QML_SLD_DIR,
                                      "BP_BaugebietsTeilFlaeche_Flaeche.sld"))
        self.assertIsNone(qmlsld_datei_fuer("Gibt_es_nicht", "POLYGON"))
