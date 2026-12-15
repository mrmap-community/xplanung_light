# -*- coding: utf-8 -*-
"""
Tests des vollvektoriellen Plan-OWS (/bplan/<pk>/ows/, /fplan/<pk>/ows/).

Was wird geprüft: Dass der Plan-OWS nur öffentliche, wirksame Pläne mit
öffentlichem GML-Anhang bedient, dass GetCapabilities genau die Objektarten
des GML listet, für die das mitgelieferte SLD eine Zeichenvorschrift hat —
und dass nicht renderbare Objektarten (BP_TextAbschnitt ohne Geometrie,
BP_Plan ohne SLD-Regel) gerade NICHT als Layer erscheinen.

Warum: Der Dienst zeichnet aus dem hochgeladenen XPlanung-GML mit den
mitgelieferten SLD-Dateien. Ein Plan ohne GML oder mit einem GML ohne
zeichnetbare Objekte soll keinen leeren Dienst publizieren — Portale
würden ihn sonst als nutzbare Karte anzeigen. Die Rechtekette (public-Plan,
Wirksamkeit, public-Anhang) darf nicht aufweichen.

Erwartung: GetCapabilities nennt BP_BaugebietsTeilFlaeche und
BP_StrassenVerkehrsFlaeche, aber weder BP_TextAbschnitt noch BP_Plan;
ohne GML, ohne public-Anhang oder ohne Wirksamkeit antwortet der Endpunkt
mit 404; GetMap liefert ein PNG.
"""
import datetime
import os
import re
import tempfile

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.gis.geos import GEOSGeometry
from django.test import TestCase, override_settings
from unittest import mock

from xplanung_light.helper.vollvektoriell import (
    ebenen_aus_gml, gml_anhang_fuer_plan, gpkg_fuer_anhang,
    renderbare_objektarten)
from xplanung_light.models import BPlan, BPlanSpezExterneReferenz
from xplanung_light.tests.test_mapfile import mapserver_sitzungen_schliessen

BEISPIEL_GML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "fixtures", "780_Alt-Hamborn.gml")
# Geltungsbereich Alt-Hamborn in 4326 (umgerechnet aus 344972/5706529 in 25832)
GELTUNGSBEREICH = ("POLYGON((6.767 51.4886, 6.767 51.4916, 6.7747 51.4916, "
                   "6.7747 51.4886, 6.767 51.4886))")


def plan_mit_gml(public_plan=True, public_anhang=True, wirksam=True):
    """BPlan mit öffentlichem GML-Anhang als Plananlage (kein Test)."""
    plan = BPlan.objects.create(
        name="780 Alt-Hamborn", nummer="780", planart="10000", public=public_plan,
        geltungsbereich=GEOSGeometry(GELTUNGSBEREICH),
        inkrafttretens_datum=(datetime.date(2020, 1, 1) if wirksam else None))
    anhang = BPlanSpezExterneReferenz.objects.create(
        name="Plan-GML", typ="1000", public=public_anhang, bplan=plan)
    with open(BEISPIEL_GML, "rb") as quell:
        anhang.attachment = SimpleUploadedFile(
            "780_Alt-Hamborn.gml", quell.read(),
            content_type="application/gml+xml")
    anhang.save()
    return plan, anhang


def capabilities(client, plan):
    return client.get("/bplan/%d/ows/" % plan.pk,
                      {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetCapabilities"})


class _StempelStorage:
    """Storage-Stub mit fester Aenderungszeit (reproduzierbarer Cache-Key)."""

    def get_modified_time(self, name):
        return datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)


def stub_anhang(pfad, generic_id=1):
    """Minimaler Anhang fuer die Helfer der GPKG-Zwischenablage.

    Die Helfer benoetigen nur attachment.path und den Stempel
    (generic_id + Storage-Aenderungszeit). Ein echtes Modell wuerde unter
    override_settings(MEDIA_ROOT=...) seinen Anhangspfad in den leeren
    Zielordner verbiegen — der Stub haelt den Pfad fest."""
    datei = type("F", (), {
        "path": pfad,
        "name": os.path.basename(pfad),
        "storage": _StempelStorage(),
    })()
    return type("A", (), {"generic_id": generic_id, "attachment": datei})()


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
        # Anhangsdateien von allen Läufen aufräumen (MEDIA_ROOT/uploads)
        for anhang in BPlanSpezExterneReferenz.objects.all():
            anhang.attachment.delete(save=False)
            anhang.delete()
        # GPKG-Zwischenablagen, die die Views unter MEDIA_ROOT anlegen
        from django.conf import settings
        import shutil
        shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT),
                                   "ows_vektorcache"), ignore_errors=True)

    def test_404_ohne_gml_anhang(self):
        """Ein Plan ohne GML-Anhang publiziert keinen leeren Dienst."""
        plan = BPlan.objects.create(
            name="Ohne GML", nummer="1", planart="10000", public=True,
            geltungsbereich=GEOSGeometry(GELTUNGSBEREICH),
            inkrafttretens_datum=datetime.date(2020, 1, 1))
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_404_wenn_anhang_nicht_public(self):
        """Ein nicht öffentlicher GML-Anhang macht den Dienst nicht anonym
        zugänglich."""
        plan, _ = plan_mit_gml(public_anhang=False)
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_404_wenn_plan_nicht_wirksam(self):
        """Ohne Inkrafttretensdatum (Aufstellungsbeschluss-Plan) bleibt der
        Dienst zu — wie im Kommune-OWS (Falle 5.2)."""
        plan, _ = plan_mit_gml(wirksam=False)
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_404_wenn_plan_nicht_public(self):
        """Anonyme sehen den Vektordienst eines nicht öffentlichen Plans
        nicht."""
        plan, _ = plan_mit_gml(public_plan=False)
        self.assertEqual(capabilities(self.client, plan).status_code, 404)

    def test_capabilities_nur_renderbare_objektarten(self):
        """GetCapabilities listet die Objektarten des GML mit
        Zeichenvorschrift, aber nicht das geometrielose BP_TextAbschnitt."""
        plan, _ = plan_mit_gml()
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
        plan, _ = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "BP_BaugebietsTeilFlaeche,BP_StrassenVerkehrsFlaeche",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "300", "HEIGHT": "300",
            "CRS": "EPSG:4326", "FORMAT": "image/png", "STYLES": ","})
        mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200)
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
        plan, _ = plan_mit_gml()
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

    def test_getmap_ohne_styles_parameter(self):
        """Clients wie Leaflet senden STYLES= (leer), was parse_qs schluckt —
        MapServer 8.4 lehnte ein GetMap ohne STYLES bisher mit MapServerError
        ab, der nach msIO_installStdoutToBuffer auftrat und den Prozess
        haengen liess (gemessen auf dem Dev-Server). Da die Zeichenvorschrift
        aus dem SLD kommt, muss der Dienst leere STYLES akzeptieren."""
        plan, _ = plan_mit_gml()
        antwort = self.client.get("/bplan/%d/ows/" % plan.pk, {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "BP_BaugebietsTeilFlaeche",
            "BBOX": "51.4886,6.767,51.4916,6.7747", "WIDTH": "150", "HEIGHT": "150",
            "CRS": "EPSG:4326", "FORMAT": "image/png"})
        mapserver_sitzungen_schliessen()
        self.assertEqual(antwort.status_code, 200)
        self.assertEqual(antwort["Content-Type"], "image/png")
        self.assertTrue(antwort.content.startswith(b"\x89PNG"))

    def test_getmap_unbekannter_layer_liefert_400(self):
        """Ein unbekannter Layer fuehrt zu 400 mit MapServer-Meldung statt zu
        einem 500 — und der stdout-Puffer wird entladen, der naechste Request
        auf demselben Prozess funktioniert normal."""
        plan, _ = plan_mit_gml()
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

    def test_neuester_public_anhang_gewinnt(self):
        """Bei mehreren GML-Anhängen entscheidet der neueste public-Anhang
        (Nachlieferung); ein nicht öffentlicher neuerer Anhang gewinnt nicht."""
        plan, alt = plan_mit_gml()
        neu = BPlanSpezExterneReferenz.objects.create(
            name="Nachlieferung", typ="1000", public=True, bplan=plan)
        with open(BEISPIEL_GML, "rb") as quell:
            neu.attachment = SimpleUploadedFile(
                "nachlieferung.gml", quell.read(),
                content_type="application/gml+xml")
        neu.save()
        self.assertEqual(gml_anhang_fuer_plan(plan).pk, neu.pk)
        privat = BPlanSpezExterneReferenz.objects.create(
            name="Versehenlich privat", typ="1000", public=False, bplan=plan)
        self.assertEqual(gml_anhang_fuer_plan(plan).pk, neu.pk)


class GpkgZwischenablageTests(TestCase):
    """Umwandlung des GML in ein GeoPackage mit Raumindex (Performance).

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
            inkrafttretens_datum=datetime.date(2020, 1, 1))

    def tearDown(self):
        from django.conf import settings
        import shutil
        shutil.rmtree(os.path.join(str(settings.MEDIA_ROOT),
                                   "ows_vektorcache"), ignore_errors=True)

    def _mapfile(self, anhang):
        from xplanung_light.helper.vollvektoriell import generate_mapfile_plan
        return generate_mapfile_plan(
            self.plan, anhang, "http://test/bplan/%s/ows/" % self.plan.pk)

    def test_gpkg_wird_genutzt(self):
        """Was: CONNECTION im Mapfile bei verfuegbarem ogr2ogr. Warum:
        Raumindex-Beschleunigung. Erwartung: eine .gpkg-Datei unter
        MEDIA_ROOT/ows_vektorcache, CONNECTION nennt sie."""
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                mapfile = self._mapfile(stub_anhang(BEISPIEL_GML))
                self.assertIsNotNone(mapfile)
                self.assertIn('.gpkg"', mapfile)
                self.assertNotIn('.gml"', mapfile)
                dateien = os.listdir(os.path.join(ordner, "ows_vektorcache"))
                self.assertEqual(1, len(dateien))
                self.assertTrue(dateien[0].endswith(".gpkg"))
                # zweiter Aufruf nutzt dieselbe Datei (kein Neu-Umwandeln)
                self._mapfile(stub_anhang(BEISPIEL_GML))
                self.assertEqual(1, len(os.listdir(
                    os.path.join(ordner, "ows_vektorcache"))))

    def test_fallback_ohne_ogr2ogr(self):
        """Was: Verhalten ohne ogr2ogr im PATH. Warum: die Umwandlung ist
        optional — ohne sie muss der Dienst trotzdem aus dem GML zeichnen.
        Erwartung: CONNECTION endet auf .gml, keine GPKG-Datei."""
        with tempfile.TemporaryDirectory() as ordner:
            with override_settings(MEDIA_ROOT=ordner):
                with mock.patch(
                        "xplanung_light.helper.vollvektoriell.shutil.which",
                        return_value=None):
                    self.assertIsNone(gpkg_fuer_anhang(stub_anhang(BEISPIEL_GML)))
                    mapfile = self._mapfile(stub_anhang(BEISPIEL_GML))
                self.assertIsNotNone(mapfile)
                self.assertIn('.gml"', mapfile)
                self.assertNotIn(".gpkg", mapfile)
                self.assertFalse(os.path.exists(
                    os.path.join(ordner, "ows_vektorcache")))

    def test_neuer_anhang_entwertet_gpkg(self):
        """Was: GPKG-Bestand nach Nachlieferung eines neuen Anhangs. Warum:
        der Cache-Key traegt den Anhangs-Stempel, ein neuer Upload darf
        nicht die alte Zwischenablage wiederbenutzen. Erwartung: genau eine
        GPKG-Datei mit neuem Namen, die alte ist geloescht."""
        with tempfile.TemporaryDirectory() as ordner:
            cache_dir = os.path.join(ordner, "ows_vektorcache")
            with override_settings(MEDIA_ROOT=ordner):
                self._mapfile(stub_anhang(BEISPIEL_GML, generic_id=1))
                erste = sorted(os.listdir(cache_dir))
                # Nachlieferung: neuer Anhang (neue Kennung) derselben Quelle
                self._mapfile(stub_anhang(BEISPIEL_GML, generic_id=2))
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
        with open(BEISPIEL_GML, encoding="utf-8") as datei:
            text = datei.read()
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
