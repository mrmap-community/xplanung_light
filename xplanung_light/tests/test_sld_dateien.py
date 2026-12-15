"""
Tests der mitgelieferten SLD-Dateien fuer die vollvektoriellen Plaene.

Was wird geprueft: Dass die aus den SE-Dateien der XPlanBox erzeugten
SLD-Dateien unter xplanung_light/mapserver/sld/ vorhanden, wohlgeformt und
vollstaendig sind: jeder NamedLayer traegt einen Objektnamen und mindestens
einen Symbolizer, und jede referenzierte ExternalGraphic-Datei liegt unter
symbols/ im Repo.

Warum: MapServer liest diese Dateien ueber STYLEITEM "sld://". Dabei waehlt
er den NamedLayer dessen sld:Name dem Layernamen entspricht — fehlt der
Name oder verweist eine ExternalGraphic ins Leere, zerstoert das den ganzen
Layer (ExternalGraphic-Fehler brechen die Anfrage mit einer Web-Application
Error ab, fehlende Fuellung zeichnet unsichtbare Plaene). Ein kaputtes SLD
faellt sonst erst zur Laufzeit im WMS auf.

Erwartung: Alle sechs SLD-Dateien parsen als XML, enthalten insgesamt
ueber 250 NamedLayer mit gueltigen Objektnamen (BP_/FP_/LP_/RP_/SO_/XP_-)
und mindestens je einem Symbolizer; alle xlink:href-Werte unter symbols/
loesen zu vorhandenen Dateien auf.
"""

import os
import re
import xml.etree.ElementTree as ET

from django.test import SimpleTestCase

SLD_ORDNER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "mapserver", "sld")
SLD_DATEIEN = ["xplanung.sld", "bp.sld", "fp.sld", "lp.sld", "rp.sld", "so.sld"]
SLD_NS = "{http://www.opengis.net/sld}"
OBJEKT_MUSTER = re.compile(r"^(BP|FP|LP|RP|SO|XP|NP|SV)_\w+$")
SYMBOLIZER = [SLD_NS + name for name in
              ("PolygonSymbolizer", "LineSymbolizer", "PointSymbolizer", "TextSymbolizer")]


class SldDateienTests(SimpleTestCase):
    """Die mitgelieferten SLD-Dateien sind vollstaendig und MapServer-tauglich."""

    def parse(self, dateiname):
        """SLD-Datei einlesen und als XML-Wurzel zurueckgeben."""
        pfad = os.path.join(SLD_ORDNER, dateiname)
        self.assertTrue(os.path.exists(pfad), "SLD-Datei fehlt: %s" % dateiname)
        return ET.parse(pfad).getroot()

    def test_alle_sld_dateien_parsen(self):
        """Alle sechs SLD-Dateien existieren und sind wohlgeformtes XML —
        ein Parsefehler liest MapServer nicht einmal an."""
        for dateiname in SLD_DATEIEN:
            with self.subTest(datei=dateiname):
                wurzel = self.parse(dateiname)
                self.assertTrue(wurzel.tag.endswith("StyledLayerDescriptor"))

    def test_namedlayer_mit_objektnamen_und_symbolizer(self):
        """Jeder NamedLayer braucht einen Objektnamen und mindestens einen
        Symbolizer: MapServer waehlt den NamedLayer nach dem Layernamen,
        ohne passenden Namen gewinnt der erste — und ein Symbolizerloser
        Layer zeichnet unsichtbar."""
        gesamt = 0
        for dateiname in SLD_DATEIEN:
            wurzel = self.parse(dateiname)
            for named_layer in wurzel.iter(SLD_NS + "NamedLayer"):
                name_el = named_layer.find(SLD_NS + "Name")
                name = (name_el.text or "").strip() if name_el is not None else ""
                self.assertRegex(name, OBJEKT_MUSTER,
                                 "%s: NamedLayer-Name %r ist keine Objektart-Kennung"
                                 % (dateiname, name))
                self.assertTrue(any(named_layer.iter(typ) for typ in SYMBOLIZER),
                                "%s/%s: NamedLayer ohne Symbolizer" % (dateiname, name))
                gesamt += 1
        self.assertGreater(gesamt, 250,
                           "ERWARTUNG: xplanung.sld deckt alle Planarten ab")

    def test_alle_external_graphics_vorhanden(self):
        """Jeder ExternalGraphic-Verweis muss sich unter symbols/ aufloesen:
        eine fehlende Datei bricht die ganze GetMap-Anfrage mit einer
        Web-Application Error ab (gemessen MapServer 8.4)."""
        referenziert = set()
        for dateiname in SLD_DATEIEN:
            wurzel = self.parse(dateiname)
            for online in wurzel.iter():
                if not online.tag.endswith("OnlineResource"):
                    continue
                href = next((v for a, v in online.attrib.items()
                             if a.endswith("href")), "")
                self.assertTrue(href.startswith("symbols/"),
                                "%s: href %r muss unter symbols/ liegen" % (dateiname, href))
                referenziert.add(href)
        for href in sorted(referenziert):
            pfad = os.path.join(SLD_ORDNER, href)
            self.assertTrue(os.path.exists(pfad), "Symbol fehlt: %s" % href)

    def test_sammeldatei_enthaelt_alle_planarten(self):
        """xplanung.sld muss jede Objektart der fuenf planartspezifischen
        Dateien ebenfalls als NamedLayer fuehren — der Mapfile-Generator
        kann wahlweise die Sammel- oder die Einzeldatei einbinden."""
        einzeln = set()
        for dateiname in SLD_DATEIEN[1:]:
            for named_layer in self.parse(dateiname).iter(SLD_NS + "NamedLayer"):
                einzeln.add(named_layer.find(SLD_NS + "Name").text.strip())
        sammel = set()
        for named_layer in self.parse("xplanung.sld").iter(SLD_NS + "NamedLayer"):
            sammel.add(named_layer.find(SLD_NS + "Name").text.strip())
        self.assertEqual(sorted(einzeln - sammel), [],
                         "Objektarten in den Einzeldateien fehlen in xplanung.sld")

    def test_wandlungsbericht_und_konverter_vorhanden(self):
        """Konverter und Umwandlungsbericht liegen bei den SLDs, damit die
        Dateien nach Katalog-Updates neu erzeugt werden koennen."""
        self.assertTrue(os.path.exists(os.path.join(SLD_ORDNER, "se_nach_sld.py")))
        bericht = os.path.join(SLD_ORDNER, "UMWANDLUNGSBERICHT.txt")
        self.assertTrue(os.path.exists(bericht))
        with open(bericht, encoding="utf-8") as f:
            self.assertGreater(len(f.read()), 100)
