"""
Integrationstests fuer die Objekt-Kennung des Beteiligungs-WMS
(views.ows_beteiligungen, mapserver/mapfiles/beteiligungen.map).

BPlan und FPlan sind eigene Tabellen: BPlan 7 und FPlan 7 haben beide plan_id = 7.
Die Unterrabfrage der Ebenen vereinigt beide Tabellen, MapServer kennt damit ein
Objekt zweimal — GetFeatureInfo und gml:id verwechseln sie. Die UNION fuehrt deshalb
eine eigene Schluesselspalte mit Praefix; plan_id bleibt fuer die Verlinkung in
mapserver/templates/offenlagen.html erhalten.

Wie in test_beteiligungen_wms.py laeuft der Kartentest mit echtem MapServer: nur
GetMap oeffnet die Ebene und prueft die DATA-Klausel wirklich.
"""

import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.gis.geos import GEOSGeometry
from django.core.cache import cache
from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from xplanung_light.models import BPlan, BPlanBeteiligung, FPlan, FPlanBeteiligung
from xplanung_light.models import AdministrativeOrganization as Orga
from xplanung_light.tests.test_mapfile import mapserver_sitzungen_schliessen
from xplanung_light.tests.test_views_ows import VIEWS, fake_mapscript

BONN = "POLYGON((6.90 50.90, 6.90 50.91, 6.91 50.91, 6.91 50.90, 6.90 50.90))"
MUENCHEN = "POLYGON((11.50 48.10, 11.50 48.11, 11.51 48.11, 11.51 48.10, 11.50 48.10))"
CLUSTER_FARBEN = {(163, 198, 117), (110, 170, 40)}
NUMMER = 7


def verfahren_laeuft(plan, orga):
    heute = timezone.localdate()
    cls = BPlanBeteiligung if isinstance(plan, BPlan) else FPlanBeteiligung
    feld = "bplan" if isinstance(plan, BPlan) else "fplan"
    cls.objects.create(
        **{feld: plan, "typ": "1000",
           "bekanntmachung_datum": heute - timedelta(days=30),
           "start_datum": heute - timedelta(days=10),
           "end_datum": heute + timedelta(days=10)})


def zwei_Plaene_gleicher_Nummer():
    """Ein BPlan 7 und ein FPlan 7 — in den Tabellen unvermeidbar, in der Ebene fatal."""
    orga = Orga.objects.create(name="OG Schilda", ls="07", ks="316", gs="001")
    bp = BPlan.objects.create(id=NUMMER, name="BP Nummer 7", planart="10000",
                              public=True, geltungsbereich=GEOSGeometry(BONN))
    fp = FPlan.objects.create(id=NUMMER, name="FP Nummer 7", planart="1000",
                              public=True, geltungsbereich=GEOSGeometry(MUENCHEN))
    for plan in (bp, fp):
        plan.gemeinde.add(orga)
        verfahren_laeuft(plan, orga)
    return bp, fp


def ebenen_klauseln(client):
    """Die beiden DATA-Zeilen, die views.ows_beteiligungen wirklich schreibt."""
    patcher = patch(f"{VIEWS}.mapscript")
    ms = fake_mapscript(patcher.start())
    try:
        client.get(reverse("beteiligungen-map"),
                   {"SERVICE": "WMS", "REQUEST": "GetCapabilities"})
        mapstring = ms.msLoadMapFromString.call_args_list[-1][0][0]
    finally:
        patcher.stop()
    klauseln = re.findall(r'DATA "([^"]*)"', mapstring)
    if len(klauseln) != 2:
        raise AssertionError("polygon- und Punkt-Ebene erwartet: %r" % klauseln)
    return klauseln


def unterabfrage(klausel):
    match = re.match(r"geom from \((.*)\) as foo using unique (\S+) using srid=\d+",
                     klausel, re.S)
    # Spatialite-Zweig: DATA nennt die reine SELECT-Anweisung, ohne Klausel
    return (match.group(1), match.group(2)) if match else (klausel, None)


def cluster_symbole(png_bytes):
    """Zaehlt die gruenen Cluster-Symbole der Punktebene im PNG."""
    import io

    from PIL import Image
    bild = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    breit, hoch = bild.size
    pixel = bild.load()

    def gruen(px):
        return any(sum(abs(a - b) for a, b in zip(px, ziel)) <= 40
                   for ziel in CLUSTER_FARBEN)

    gesehen = [[False] * breit for _ in range(hoch)]
    zahl = 0
    for y in range(hoch):
        for x in range(breit):
            if gesehen[y][x] or not gruen(pixel[x, y]):
                continue
            zahl += 1
            rand = [(x, y)]
            gesehen[y][x] = True
            while rand:
                cx, cy = rand.pop()
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1),
                               (cx - 1, cy - 1), (cx + 1, cy - 1), (cx - 1, cy + 1),
                               (cx + 1, cy + 1)):
                    if (0 <= nx < breit and 0 <= ny < hoch and not gesehen[ny][nx]
                            and pixel[nx, ny] != (0, 0, 0) and gruen(pixel[nx, ny])):
                        gesehen[ny][nx] = True
                        rand.append((nx, ny))
    return zahl


class SchluesselTests(TransactionTestCase):
    """
    Objekt-Kennung der vereinigten Ebene.

    Der Kartentest laeuft ohne MapServer-Mock: ein GetCapabilities oeffnet die
    Ebenen nicht, die DATA-Klausel wuerde also nie geprueft.
    """

    @classmethod
    def tearDownClass(cls):
        """Siehe mapserver_sitzungen_schliessen(): der GetMap-Test oeffnet die Ebene."""
        super().tearDownClass()
        mapserver_sitzungen_schliessen()

    def setUp(self):
        cache.clear()
        self.bp, self.fp = zwei_Plaene_gleicher_Nummer()

    def test_gleiche_Nummer_unterschiedliche_Schluessel(self):
        """
        Was wird geprüft:
            Ein BPlan und ein FPlan mit derselben Tabellen-Nummer (7) laufen durch
            die von der View erzeugten DATA-Zeilen beider Ebenen; gesammelt werden
            plan_id und plan_schluessel.

        Warum:
            BPlan und FPlan sind eigene Tabellen, ihre id wiederholt sich. MapServer
            bekam mit "using unique plan_id" zweimal dieselbe Kennung und hielt zwei
            Plaene fuer ein Objekt — GetFeatureInfo und gml:id verwechselten sie.

        Erwartung:
            Zweimal plan_id 7, aber verschiedene Schluessel bplan_7 und fplan_7 —
            in der Polygon- wie in der Punktebene. plan_id bleibt dabei erhalten.
        """
        poly_klausel, point_klausel = ebenen_klauseln(self.client)
        for klausel in (poly_klausel, point_klausel):
            sql, eindeutige = unterabfrage(klausel)
            with connection.cursor() as cur:
                cur.execute("SELECT plan_id, plan_schluessel FROM ({0}) as foo "
                            "ORDER BY plan_schluessel".format(sql))
                reihen = cur.fetchall()
            self.assertEqual([7, 7], [reihe[0] for reihe in reihen],
                             "plan_id bleibt fuer die Verlinkung unveraendert")
            self.assertEqual(["bplan_7", "fplan_7"],
                             sorted(reihe[1] for reihe in reihen))
            if eindeutige is not None:  # PostGIS: die Klausel muss den Schluessel nennen
                self.assertEqual("plan_schluessel", eindeutige)

    def test_wfs_gml_id_ist_eindeutig(self):
        """
        Was wird geprüft:
            Ein WFS-GetFeature über die vereinigten Ebenen mit den beiden Plänen
            gleicher Nummer; gesammelt werden die Objekt-Kennungen der GML-Ausgabe.

        Warum:
            Nur die Kennung macht die Pläne für einen Client unterscheidbar. Mit
            „using unique plan_id" und gml_featureid plan_id lieferte der Dienst
            beide Pläne unter derselben Kennung — ein Client, der über die Kennung
            geht, behält einen von beiden. (GetFeatureInfo verwechselte sie auf
            MapServer 8.4 nicht, die GML-Ausgabe nachweislich schon.)

        Erwartung:
            Sechs Kennungen, sechs verschiedene — je Plan drei, mit Präfix
            bplan_ bzw. fplan_.
        """
        import re
        antwort = self.client.get(reverse("beteiligungen-map"), {
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
            "TYPENAME": "offenlagen", "MAXFEATURES": 10,
        })
        self.assertEqual(200, antwort.status_code)
        kennungen = re.findall(r'(?:gml:id|fid)="([^"]+)"',
                               antwort.content.decode("utf-8", "replace"))
        self.assertTrue(kennungen, "GML-Ausgabe ohne Kennungen")
        self.assertEqual(len(kennungen), len(set(kennungen)),
                         "Kennungen sind nicht eindeutig: %r" % kennungen)
        self.assertTrue(any("bplan_" in kennung for kennung in kennungen))
        self.assertTrue(any("fplan_" in kennung for kennung in kennungen))

    def test_getmap_zeichnet_beide_Plaene_gleicher_Nummer(self):
        """
        Was wird geprüft:
            Echter GetMap mit den beiden Plaenen gleicher Nummer; gezählt werden die
            grünen Cluster-Symbole im PNG.

        Warum:
            Nur der echte Aufruf öffnet die Ebene und führt die DATA-Klausel aus —
            auch gegen die Änderung des Objektschlüssels: MapServer muss die
            textliche Spalte in „using unique" als Kennung akzeptieren und beide
            Pläne zeichnen.

        Erwartung:
            Ein PNG mit zwei grünen Cluster-Symbolen (Bonn und München).
        """
        antwort = self.client.get(reverse("beteiligungen-map"), {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": "offenlagen,offenlagen_cluster", "FORMAT": "image/png",
            "CRS": "EPSG:4326", "BBOX": "47.5,6.5,54.5,12.5",
            "WIDTH": 300, "HEIGHT": 300,
        })
        self.assertEqual(200, antwort.status_code)
        self.assertIn("image/png", antwort["Content-Type"])
        self.assertEqual(2, cluster_symbole(antwort.content),
                         "zwei Plaene gleicher Nummer, zwei Punkte")
