"""
Integrationstests fuer den Beteiligungs-WMS (views.ows_beteiligungen) und die
Beteiligungsliste: beide muessen dasselbe Verfahrensfenster zeigen.

Anlass: die Zahl der Punktobjekte auf der Karte war kleiner als die "Anzahl" der
Liste /beteiligungen/. Ein Grund war ein echter Fehler — die DATA-Zeilen der Ebenen
vergleichen bekanntmachung_datum und end_datum (beides date-Spalten) mit now(),
schlossen also das Verfahren am letzten Tag aus, waehrend die Liste es zeigte.

Anders als die uebrigen OWS-Tests laeuft hier der MapServer **nicht** gemockt, wo es
um die Zeichnung geht: ein GetCapabilities oeffnet die Ebenen nicht, deshalb fiel
eine kaputte DATA-Zeile in den bisherigen Tests nie auf. Fuer die SQL-Pruefungen wird
mapscript nur gemockt, um den erzeugten Mapfile-Text zu bekommen; die DATA-Zeilen
laufen dann als echte Abfrage gegen die Bank — auf beiden Banken.
"""

import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.contrib.gis.geos import GEOSGeometry
from django.core.cache import cache
from django.db import connection
from django.test import RequestFactory, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from xplanung_light.models import (BPlan, BPlanBeteiligung)
from xplanung_light.models import AdministrativeOrganization as Orga
from xplanung_light.tests.test_mapfile import mapserver_sitzungen_schliessen
from xplanung_light.tests.test_views_ows import VIEWS, fake_mapscript
from xplanung_light.views.beteiligung import BeteiligungenListView

BONN = "POLYGON((6.90 50.90, 6.90 50.91, 6.91 50.91, 6.91 50.90, 6.90 50.90))"
MUENCHEN = "POLYGON((11.50 48.10, 11.50 48.11, 11.51 48.11, 11.51 48.10, 11.50 48.10))"
HAMBURG = "POLYGON((9.99 53.55, 9.99 53.56, 10.00 53.56, 10.00 53.55, 9.99 53.55))"

# die beiden Farben des Cluster-Symbols aus beteiligungen.map
CLUSTER_FARBEN = {(163, 198, 117), (110, 170, 40)}


def plan_mit_verfahren(name, geom, ende, orga):
    """Oeffentlicher BPlan mit genau einem Verfahren, bekanntgemacht vor 30 Tagen."""
    heute = timezone.localdate()
    plan = BPlan.objects.create(name=name, planart="10000", public=True,
                                geltungsbereich=GEOSGeometry(geom))
    plan.gemeinde.add(orga)
    BPlanBeteiligung.objects.create(
        bplan=plan, typ="1000",
        bekanntmachung_datum=heute - timedelta(days=30),
        start_datum=heute - timedelta(days=10),
        end_datum=ende)
    return plan


def daten_anlegen():
    """Drei Plaene weit auseinander, eines der Verfahren endet heute, eines war zu Ende."""
    orga = Orga.objects.create(name="OG Schilda", ls="07", ks="316", gs="001")
    heute = timezone.localdate()
    plan_mit_verfahren("BP endet heute", BONN, heute, orga)
    plan_mit_verfahren("BP laeuft noch", MUENCHEN, heute + timedelta(days=10), orga)
    plan_mit_verfahren("BP war gestern zu Ende", HAMBURG,
                       heute - timedelta(days=1), orga)
    return orga


def ebenen_sql(client):
    """Die beiden DATA-Zeilen, die views.ows_beteiligungen wirklich in den Mapfile schreibt."""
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
        raise AssertionError("polygon- und Punkt-Ebene erwartet, gefunden: %r" % klauseln)

    def unterabfrage(klausel):
        match = re.match(r"geom from \((.*)\) as foo using unique \S+ using srid=\d+",
                         klausel, re.S)
        # Spatialite-Zweig: DATA nennt die reine SELECT-Anweisung
        return match.group(1) if match else klausel

    return unterabfrage(klauseln[0]), unterabfrage(klauseln[1])


def reihen(sql, spalten):
    with connection.cursor() as cur:
        cur.execute("SELECT {0} FROM ({1}) as foo ORDER BY 1".format(
            ", ".join(spalten), sql))
        return cur.fetchall()


def cluster_symbole(png_bytes):
    """Zaehlt zusammenhaengende gruenen Flaechen — die Cluster-Symbole der Punktebene."""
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


class VerfahrenFensterTests(TransactionTestCase):
    """
    Verfahrensfenster: die letzten drei Tage muessen Liste und Karte gleich sehen.

    GetMap und GetFeatureInfo oeffnen die Ebenen wirklich; die Tests hier spielen
    deshalb ohne MapServer-Mock, wenn gezeichnet wird.
    """

    @classmethod
    def tearDownClass(cls):
        """Siehe mapserver_sitzungen_schliessen(): der GetMap-Test oeffnet die Ebene."""
        super().tearDownClass()
        mapserver_sitzungen_schliessen()

    def setUp(self):
        cache.clear()
        self.orga = daten_anlegen()

    def _liste(self):
        """Die Zeilen der Bürgerliste /beteiligungen/ (anonymer Aufruf)."""
        view = BeteiligungenListView()
        view.request = RequestFactory().get("/beteiligungen/")
        view.request.user = AnonymousUser()
        return view.get_queryset()

    def test_verfahren_am_letzten_tag_ist_in_der_ebene(self):
        """
        Was wird geprüft:
            Die von der View erzeugten DATA-Zeilen beider Ebenen werden gegen die
            Bank ausgeführt: drei Verfahren, davon eines mit end_datum = heute und
            eines mit end_datum = gestern.

        Warum:
            Die DATA-Zeilen verglichen die date-Spalten mit now() (PostGIS) bzw.
            date() (Spatialite, antwortet in UTC). Damit war das Verfahren an seinem
            letzten Tag auf der Karte weg, obwohl die Liste es zeigte — und weil die
            übrige Suite mapscript mockt, wurde nie eine DATA-Zeile wirklich ausgeführt.

        Erwartung:
            Beide Ebenen liefern „BP endet heute“ und „BP laeuft noch“, nicht aber
            „BP war gestern zu Ende“.
        """
        poly_sql, point_sql = ebenen_sql(self.client)
        poly_namen = sorted(reihe[0] for reihe in reihen(poly_sql, ["name"]))
        self.assertEqual(["BP endet heute", "BP laeuft noch"], poly_namen)
        # die Punktebene führt keine Namen, also über die Zahl der Punkte
        self.assertEqual(2, len(reihen(point_sql, ["plan_id"])))

    def test_liste_und_ebene_zaehlen_dasselbe(self):
        """
        Was wird geprüft:
            Zahl der Zeilen der Beteiligungsliste gegen Zahl der Polygon-Reihen der
            Ebene, je Plan mit genau einem laufenden Verfahren.

        Warum:
            Liste („Anzahl: n“) und Kartenbild sind die zwei Zahlen, die ein Bürger
            vergleicht; sie durften nicht auseinanderlaufen.

        Erwartung:
            Beide Zahlen sind gleich.
        """
        poly_sql, _ = ebenen_sql(self.client)
        self.assertEqual(self._liste().count(),
                         len(reihen(poly_sql, ["plan_id"])))

    def test_getmap_zeichnet_jedes_laufende_verfahren(self):
        """
        Was wird geprüft:
            Ein echter GetMap des Beteiligungs-WMS über drei weit auseinander
            liegende Geltungsbereiche, von denen zwei zeichenbar laufende Verfahren
            haben; gezählt werden die Cluster-Symbole im PNG.

        Warum:
            Nur der echte Aufruf öffnet die Ebene und führt die DATA-Zeile aus. Ein
            GetCapabilities öffnet die Layer nicht, deshalb blieben Fehler in der
            DATA-Klausel (falscher Treiber, falsches SRID, ausgeschlossener letzter
            Tag) in den Tests bisher unsichtbar.

        Erwartung:
            Ein PNG mit genau zwei grünen Cluster-Symbolen — Bonner und Münchner
            Plan. Eins wäre der weggefallene letzte Tag, drei das abgelaufene
            Verfahren.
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
                         "zwei laufende Verfahren, zwei Punkte")
