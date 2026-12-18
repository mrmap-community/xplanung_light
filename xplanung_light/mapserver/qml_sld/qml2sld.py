#!/usr/bin/env python3
"""
Wandelt QGIS-Stile (.qml) in SLD 1.0.0 um und extrahiert eingebettete SVG-Symbole.

Erzeuger des vierten Plan-OWS-Stils "qmlsld": die .sld-Dateien und SVG-Planzeichen
dieses Ordners stammen aus diesem Skript, gelaufen über die QML-Zeichenvorschriften
des xplan-reader 0.37.0 (GPL v3, kreis-viersen/xplan-reader — Herkunftsvermerk statt
Lizenztext, wie bei den SE-Vorlagen der XPlanBox im Stil "mapfile" ueblich; die
Lizenz des Vorlagenwerks pflegt das Repo). Anders als der "qml"-Stil uebersetzt
dieser Weg die Symbole nicht selbst, sondern uebergibt sie QGIS' eigenem
SLD-Export — deshalb bleiben Schraffuren und verschachtelte Symbolizer erhalten,
die dem Hand-Konverter entgehen (gemessen am Beispielplan Alt-Hamborn gegen das
von QGIS gerenderte Referenzbild: 56,8 % exakte Pixel gegenueber 42,1 %).

Die erzeugten Dateien liegen im Repo; zur Laufzeit braucht der Dienst kein QGIS —
genau wie beim "qml"-Stil, dessen Konverter qml_nach_mapfile.py ebenfalls nur bei
Katalog-Aktualisierungen laeuft. Laeuft mit dem Python, in dem PyQGIS installiert
ist (Debian: python3-qgis):

    QT_QPA_PLATFORM=offscreen python3 qml2sld.py <qml-verzeichnis> \
        xplanung_light/mapserver/qml_sld [--dpi 96] [--href-prefix symbole/]

Vorgehen
1. Maßeinheiten: QGIS exportiert Größen ohne Einheit. Deshalb werden vor dem Export alle
   Millimeter-/Punkt-Werte in Pixel umgerechnet (--dpi). Werte in Kartenmetern (RenderMetersInMapUnits)
   hängen vom Maßstab ab: Regeln mit solchen Symbolen werden in Maßstabsbänder zerlegt (Faktor 2),
   je Band wird in Pixel für den mittleren Maßstab des Bandes umgerechnet.
2. Der SLD-Export von QGIS (SE 1.1.0) wird nach SLD 1.0.0 (CssParameter) überführt, geeignet für MapServer.
3. Eingebettete SVGs (base64) werden als Dateien nach <ausgabe>/<href-prefix> geschrieben,
   param(fill)/param(outline) werden mit den Farben aus dem Stil belegt.
4. Beschriftungen mit QGIS-Ausdrücken (CASE WHEN ...) lassen sich nicht in SLD ausdrücken und
   werden weggelassen. Alles, was nicht übertragbar ist, steht im Bericht (bericht.csv).
"""
import argparse
import base64
import copy
import csv
import hashlib
import math
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qgis_filter import Nicht, uebersetze  # noqa: E402

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from qgis.core import QgsApplication, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtXml import QDomDocument  # noqa: E402

NS_SLD = "http://www.opengis.net/sld"
NS_SE = "http://www.opengis.net/se"
NS_OGC = "http://www.opengis.net/ogc"
NS_XLINK = "http://www.w3.org/1999/xlink"
GEOMETRIE = {"Flaeche": "MultiPolygon", "Fläche": "MultiPolygon", "Linie": "MultiLineString", "Punkt": "MultiPoint"}

# Symbolebenen, die QGIS nicht nach SLD exportieren kann
NICHT_UEBERTRAGBAR = {"Lineburst", "ArrowLine", "ShapeburstFill", "GeometryGenerator", "RasterFill",
                      "GradientFill", "RandomMarkerFill", "InterpolatedLine", "RasterLine"}
MAPEINHEITEN = {"RenderMetersInMapUnits", "MapUnit"}
ZAHL = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
BAND_GRENZEN = [1, 125, 250, 500, 1000, 2000, 4000, 8000, 16000, 32000, 64000]
OBERGRENZE = 64000          # darüber bleibt die Größe des letzten Bandes
OFFEN = 1_000_000           # scalemaxdenom ab hier = unbegrenzt


# --------------------------------------------------------------------------- Einheiten

def faktor(einheit, dpi, massstab):
    """Faktor Wert -> Pixel. None, wenn nicht umzurechnen (z. B. Prozent)."""
    if einheit in ("MM", "Millimeters"):
        return dpi / 25.4
    if einheit in ("Point", "Points"):
        return dpi / 72.0
    if einheit in ("Inch", "Inches"):
        return dpi
    if einheit in ("Pixel", "Pixels"):
        return 1.0
    if einheit in MAPEINHEITEN:
        return dpi / (massstab * 0.0254)   # 1 m Karte -> Pixel bei 1:massstab
    return None


def skaliere_wert(wert, f):
    return ZAHL.sub(lambda m: f"{float(m.group()) * f:.4g}" if float(m.group()) else m.group(), wert)


def optionen(layer_el):
    """Option-Elemente der obersten Option-Map eines Symbolebenen-<layer>."""
    top = layer_el.find("Option")
    return {o.get("name"): o for o in top.findall("Option")} if top is not None else {}


def hat_mapeinheiten(el):
    for layer in el.iter("layer"):
        for name, o in optionen(layer).items():
            if name.endswith("_unit") and o.get("value") in MAPEINHEITEN:
                return True
    return False


def rechne_um(symbol_el, dpi, massstab):
    """Rechnet alle Maße der Symbolebenen (rekursiv) in Pixel um."""
    for layer in symbol_el.iter("layer"):
        opts = optionen(layer)
        for name, o in opts.items():
            if not name.endswith("_unit"):
                continue
            basis = opts.get(name[:-5])
            f = faktor(o.get("value"), dpi, massstab)
            if f is None:
                continue
            if basis is not None and basis.get("value"):
                basis.set("value", skaliere_wert(basis.get("value"), f))
            o.set("value", "Pixel")


# --------------------------------------------------------------------------- QML vorbereiten

def regel_bereich(regel):
    lo = int(float(regel.get("scalemindenom") or 1)) if regel.get("scalemindenom") else 1
    hi = int(float(regel.get("scalemaxdenom"))) if regel.get("scalemaxdenom") else OFFEN
    return lo, hi


def baender(lo, hi):
    """Zerlegt [lo, hi] an den festen Grenzen. Liefert (von, bis, referenzmaßstab)."""
    grenzen = [g for g in BAND_GRENZEN if lo < g < min(hi, OBERGRENZE)]
    punkte = [lo] + grenzen + [hi]
    out = []
    for a, b in zip(punkte, punkte[1:]):
        ref = math.sqrt(max(a, 125) * min(b, OBERGRENZE)) if a < OBERGRENZE else OBERGRENZE
        out.append((a, b, max(ref, 1.0)))
    return out


MARKER = "\u2063"   # unsichtbares Zeichen, trennt Regelbezeichnung und Filter-Schlüssel


def verarbeite_filter(regeln_el, speicher, bericht):
    """Übersetzt die QGIS-Filter selbst nach OGC-Filter (QGIS-Funktionen wie try() sind in SLD nicht definiert)."""
    for regel in list(regeln_el.findall("rule")):
        text = (regel.get("filter") or "").strip()
        if not text or text == "ELSE":
            continue
        try:
            art, element = uebersetze(text)
        except Nicht as e:
            bericht.append(("warnung", f"Filter nicht lesbar ({e}), Regel entfällt: {text[:80]}"))
            regeln_el.remove(regel)
            continue
        if art == "nie":
            bericht.append(("hinweis", f"Regel entfällt (nur für Listenattribute/Geometrietests zutreffend): {regel.get('label', '')}"))
            regeln_el.remove(regel)
            continue
        regel.set("filter", "")
        if art == "filter":
            schluessel = str(len(speicher))
            speicher[schluessel] = element
            regel.set("label", (regel.get("label") or "") + MARKER + schluessel)


def uebertrage_linienmuster(wurzel):
    """
    QGIS exportiert LinePatternFill mit den Eigenschaften der Musterebene selbst (Farbe, Linienbreite).
    Das eigentliche Aussehen steht aber im Untersymbol (SimpleLine). Beides wird hier angeglichen,
    sonst gehen Farbe und Streifenbreite im SLD verloren.
    """
    n = 0
    for layer in wurzel.iter("layer"):
        if layer.get("class") != "LinePatternFill":
            continue
        sub = layer.find("symbol")
        if sub is None:
            continue
        linie = next((l for l in sub.findall("layer") if l.get("class") == "SimpleLine"), None)
        if linie is None:
            continue
        mein, ihr = optionen(layer), optionen(linie)
        for von, nach in (("line_color", "color"), ("line_width", "line_width"),
                          ("line_width_unit", "line_width_unit")):
            if von in ihr and nach in mein:
                mein[nach].set("value", ihr[von].get("value"))
                n += 1
    return n


def bereite_vor(qml_text, dpi, bericht, filter_speicher):
    wurzel = ET.fromstring(qml_text)
    uebertrage_linienmuster(wurzel)
    renderer = wurzel.find(".//renderer-v2")
    if renderer is None:
        return wurzel
    symbole = renderer.find("symbols")
    if symbole is None:  # nullSymbol-Renderer: nichts zu zeichnen
        bericht.append(("warnung", "Stil ohne Symbole (nullSymbol), nichts zu übertragen"))
        return wurzel
    namen = {s.get("name"): s for s in symbole.findall("symbol")} if symbole is not None else {}
    zaehler = [0]

    def neues_symbol(orig, massstab):
        kopie = copy.deepcopy(orig)
        zaehler[0] += 1
        name = f"band{zaehler[0]}"
        kopie.set("name", name)
        rechne_um(kopie, dpi, massstab)
        symbole.append(kopie)
        return name

    def verarbeite(regeln_el, eltern_lo, eltern_hi):
        for regel in list(regeln_el.findall("rule")):
            lo, hi = regel_bereich(regel)
            lo, hi = max(lo, eltern_lo), min(hi, eltern_hi)
            kinder = regel.findall("rule")
            if kinder:
                verarbeite(regel, lo, hi)
            sym = regel.get("symbol")
            if sym is None or sym not in namen:
                continue
            orig = namen[sym]
            if hat_mapeinheiten(orig) and not kinder:
                position = list(regeln_el).index(regel)
                regeln_el.remove(regel)
                for i, (a, b, ref) in enumerate(baender(lo, hi)):
                    neu = copy.deepcopy(regel)
                    neu.set("scalemindenom", str(a))
                    neu.set("scalemaxdenom", str(b))
                    neu.set("key", f"{regel.get('key', 'r')}-b{i}")
                    neu.set("symbol", neues_symbol(orig, ref))
                    regeln_el.insert(position + i, neu)
            else:
                regel.set("symbol", neues_symbol(orig, 1000.0))  # Maßstab spielt ohne Kartenmeter keine Rolle

    regeln = renderer.find("rules")
    if regeln is not None:
        verarbeite_filter(regeln, filter_speicher, bericht)
        verarbeite(regeln, 1, OFFEN * 10)
    else:
        # singleSymbol / categorized: ein Symbol, kein Maßstabsbereich
        for sym in symbole.findall("symbol"):
            if hat_mapeinheiten(sym):
                bericht.append(("warnung", "Kartenmeter-Symbol ohne Regel: Referenzmaßstab 1:1000 angenommen"))
                rechne_um(sym, dpi, 1000.0)
            else:
                rechne_um(sym, dpi, 1000.0)
    # nicht mehr referenzierte Original-Symbole entfernen
    benutzt = {r.get("symbol") for r in renderer.iter("rule")}
    if regeln is not None:
        for s in list(symbole.findall("symbol")):
            if s.get("name") not in benutzt:
                symbole.remove(s)
    return wurzel


# --------------------------------------------------------------------------- Nachbearbeitung SLD

def lokal(tag):
    return tag.split("}")[-1]


def konvertiere_knoten(el, svg_schreiber, bericht):
    """Baut einen SE-1.1-Knoten als SLD-1.0-Knoten (Namespace sld/ogc) nach."""
    ns = el.tag[1:].split("}")[0] if el.tag.startswith("{") else ""
    name = lokal(el.tag)
    if ns == NS_OGC:
        neu = ET.Element(f"{{{NS_OGC}}}{name}")
    else:
        neu = ET.Element(f"{{{NS_SLD}}}{'CssParameter' if name == 'SvgParameter' else name}")
    for k, v in el.attrib.items():
        if k == "uom":
            continue
        neu.set(k, v)
    neu.text = el.text if (el.text and el.text.strip()) else None
    if neu.text and re.fullmatch(r"-?\d+\.\d{4,}", neu.text.strip()):
        neu.text = f"{float(neu.text):.4g}"  # Gleitkommarauschen aus dem QGIS-Export entfernen
    if name in ("Gap", "InitialGap"):
        # SLD 1.0 / MapServer erwarten den Zahlenwert als Text, nicht als ogc:Literal
        lit = el.find(f"{{{NS_OGC}}}Literal")
        if lit is not None and lit.text:
            neu.text = f"{float(lit.text):.4g}"
        return neu
    for kind in el:
        if kind.tag is ET.Comment or kind.tag is ET.PI:
            continue
        if lokal(kind.tag) in ("VendorOption", "Description"):
            continue
        neu.append(konvertiere_knoten(kind, svg_schreiber, bericht))
    return neu


def externe_grafiken_bereinigen(wurzel, svg_schreiber, bericht):
    """Ersetzt base64-SVG-Verweise durch Dateiverweise; entfernt doppelte Fallbacks."""
    for graphic in wurzel.iter(f"{{{NS_SLD}}}Graphic"):
        ext = graphic.findall(f"{{{NS_SLD}}}ExternalGraphic")
        behalten = []
        gesehen = set()
        for e in ext:
            res = e.find(f"{{{NS_SLD}}}OnlineResource")
            href = res.get(f"{{{NS_XLINK}}}href", "") if res is not None else ""
            if href.startswith("base64:"):
                roh, _, abfrage = href[len("base64:"):].partition("?")
                svg = base64.b64decode(roh).decode("utf-8", "replace")
                parameter = dict(urllib.parse.parse_qsl(abfrage))
                datei = svg_schreiber(svg, parameter)
                res.set(f"{{{NS_XLINK}}}href", datei)
                href = datei
            elif href and not href.startswith("symbole/") and not href.startswith("http"):
                roh, _, abfrage = href.partition("?")
                kandidat = roh if roh.startswith("/") else os.path.join("/usr/share/qgis/svg", roh)
                if os.path.isfile(kandidat) and not any(
                        x.find(f"{{{NS_SLD}}}OnlineResource").get(f"{{{NS_XLINK}}}href", "").startswith("symbole/")
                        and False for x in behalten):
                    svg = open(kandidat, encoding="utf-8", errors="replace").read()
                    datei = svg_schreiber(svg, dict(urllib.parse.parse_qsl(abfrage)))
                    res.set(f"{{{NS_XLINK}}}href", datei)
                    href = datei
                else:
                    graphic.remove(e)
                    continue
            if href in gesehen:
                graphic.remove(e)
                continue
            gesehen.add(href)
            behalten.append(e)
        if behalten:
            # MapServer nimmt bei ExternalGraphic + Mark das Mark und ignoriert die Grafik: Fallback entfernen
            for mark in graphic.findall(f"{{{NS_SLD}}}Mark"):
                graphic.remove(mark)


def svg_belegen(svg, p):
    """QGIS-Parameter param(fill) usw. mit den Stilwerten belegen."""
    standard = {"fill": p.get("fill", "#000000"), "fill-opacity": p.get("fill-opacity", "1"),
                "outline": p.get("outline", "#000000"), "outline-opacity": p.get("outline-opacity", "1"),
                "outline-width": p.get("outline-width", "1")}

    def ersetze(m):
        name, _, vorgabe = m.group(1).partition(")")  # nicht erwartet; Schutz
        return standard.get(m.group(1), m.group(2) or "")

    return re.sub(r"param\(([\w-]+)\)(?:\s*([^\"'\s;>]*))?", lambda m: standard.get(m.group(1), m.group(2) or ""), svg) \
        if "param(" in svg else svg


def baue_sld_10(rohes_sld, name, svg_schreiber, bericht, filter_speicher):
    quelle = ET.fromstring(rohes_sld)
    ET.register_namespace("", NS_SLD)
    ET.register_namespace("ogc", NS_OGC)
    ET.register_namespace("xlink", NS_XLINK)
    sld = ET.Element(f"{{{NS_SLD}}}StyledLayerDescriptor", {"version": "1.0.0"})
    layer = ET.SubElement(sld, f"{{{NS_SLD}}}NamedLayer")
    ET.SubElement(layer, f"{{{NS_SLD}}}Name").text = name
    stil = ET.SubElement(layer, f"{{{NS_SLD}}}UserStyle")
    ET.SubElement(stil, f"{{{NS_SLD}}}Name").text = name
    ET.SubElement(stil, f"{{{NS_SLD}}}Title").text = name
    fts = ET.SubElement(stil, f"{{{NS_SLD}}}FeatureTypeStyle")
    quell_fts = quelle.find(f".//{{{NS_SE}}}FeatureTypeStyle")
    anzahl_symbolizer = 0
    for regel in quell_fts.findall(f"{{{NS_SE}}}Rule"):
        r = ET.SubElement(fts, f"{{{NS_SLD}}}Rule")
        rname = regel.findtext(f"{{{NS_SE}}}Name") or ""
        titel = regel.findtext(f"{{{NS_SE}}}Description/{{{NS_SE}}}Title") or rname
        eigener_filter = None
        if MARKER in rname:
            rname, _, schluessel = rname.partition(MARKER)
            eigener_filter = filter_speicher.get(schluessel)
        titel = titel.partition(MARKER)[0]
        if rname.strip():
            ET.SubElement(r, f"{{{NS_SLD}}}Name").text = rname.strip()
        if titel.strip():
            ET.SubElement(r, f"{{{NS_SLD}}}Title").text = titel.strip()
        if eigener_filter is not None:
            f_el = ET.SubElement(r, f"{{{NS_OGC}}}Filter")
            f_el.append(copy.deepcopy(eigener_filter))
        else:
            filt = regel.find(f"{{{NS_OGC}}}Filter")
            if filt is not None:
                r.append(konvertiere_knoten(filt, svg_schreiber, bericht))
        if regel.find(f"{{{NS_SE}}}ElseFilter") is not None:
            ET.SubElement(r, f"{{{NS_SLD}}}ElseFilter")
        for tag in ("MinScaleDenominator", "MaxScaleDenominator"):
            t = regel.findtext(f"{{{NS_SE}}}{tag}")
            if t is not None:
                ET.SubElement(r, f"{{{NS_SLD}}}{tag}").text = t
        for sym in regel:
            n = lokal(sym.tag)
            if not n.endswith("Symbolizer"):
                continue
            if n == "TextSymbolizer":
                label = sym.find(f"{{{NS_SE}}}Label")
                if label is None or label.find(f"{{{NS_OGC}}}PropertyName") is None:
                    bericht.append(("hinweis", "Beschriftung mit QGIS-Ausdruck nicht in SLD übertragbar, weggelassen"))
                    continue
            r.append(konvertiere_knoten(sym, svg_schreiber, bericht))
            anzahl_symbolizer += 1
        if not any(lokal(k.tag).endswith("Symbolizer") for k in r):
            fts.remove(r)
    externe_grafiken_bereinigen(sld, svg_schreiber, bericht)
    return sld, anzahl_symbolizer


# --------------------------------------------------------------------------- Hauptprogramm

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("qml_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--dpi", type=float, default=96.0)
    ap.add_argument("--href-prefix", default="symbole/")
    a = ap.parse_args()

    os.makedirs(a.out_dir, exist_ok=True)
    symbol_dir = os.path.join(a.out_dir, a.href_prefix)
    os.makedirs(symbol_dir, exist_ok=True)
    app = QgsApplication([], False)
    app.initQgis()

    berichte = []
    svg_namen = {}

    HERKUNFT = ("<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des "
                "xplan-reader 0.37.0\n     (GPL v3, kreis-viersen/xplan-reader) — "
                "nicht von Hand aendern. -->\n")

    def svg_schreiber(svg, parameter):
        text = svg_belegen(svg, parameter)
        h = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
        if h not in svg_namen:
            datei = f"sym_{h}.svg"
            with open(os.path.join(symbol_dir, datei), "w", encoding="utf-8") as f:
                f.write(text + HERKUNFT)
            svg_namen[h] = datei
        return a.href_prefix + svg_namen[h]

    for pfad in sorted(os.listdir(a.qml_dir)):
        if not pfad.endswith(".qml"):
            continue
        name = pfad[:-4]
        bericht = []
        suffix = name.rsplit("_", 1)[-1]
        geom = GEOMETRIE.get(suffix)
        if geom is None:
            berichte.append((name, "fehler", "Geometrietyp aus Dateinamen nicht erkennbar"))
            continue
        with open(os.path.join(a.qml_dir, pfad), encoding="utf-8") as f:
            text = f.read()
        # Hinweise auf Nicht-Übertragbares aus dem Original
        klassen = set(re.findall(r'<layer[^>]*class="([^"]+)"', text))
        for k in sorted(klassen & NICHT_UEBERTRAGBAR):
            bericht.append(("warnung", f"Symbolebene {k} nicht in SLD übertragbar, wird von QGIS ausgelassen"))
        if re.search(r'<Option name="properties">\s*<Option name="[^"]+" type="Map">', text):
            bericht.append(("hinweis", "datengesteuerte Eigenschaften (Ausdrücke für Farbe/Größe) gehen verloren"))
        filter_speicher = {}
        wurzel = bereite_vor(text, a.dpi, bericht, filter_speicher)
        modifiziert = ET.tostring(wurzel, encoding="unicode")
        tmp = os.path.join(a.out_dir, f".tmp_{name}.qml")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(modifiziert)
        lyr = QgsVectorLayer(f"{geom}?crs=EPSG:25832", name, "memory")
        msg, ok = lyr.loadNamedStyle(tmp)
        os.remove(tmp)
        if not ok:
            berichte.append((name, "fehler", f"QML nicht ladbar: {msg}"))
            continue
        doc = QDomDocument()
        lyr.exportSldStyle(doc, "")
        sld, n = baue_sld_10(doc.toString(0), name, svg_schreiber, bericht, filter_speicher)
        if n == 0:
            berichte.append((name, "fehler", "kein Symbolizer erzeugt (leerer Stil)"))
            continue
        ET.indent(sld)
        # Herkunftsvermerk direkt nach der XML-Deklaration (ein Kommentar muss
        # dort stehen; ElementTree kann ihn nicht mit schreiben)
        with open(os.path.join(a.out_dir, name + ".sld"), "w", encoding="utf-8") as f:
            f.write("<?xml version='1.0' encoding='utf-8'?>\n" + HERKUNFT
                    + ET.tostring(sld, encoding="unicode") + "\n")
        for art, text in bericht:
            berichte.append((name, art, text))
        berichte.append((name, "ok", f"{n} Symbolizer"))

    with open(os.path.join(a.out_dir, "bericht.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Datei", "Art", "Text"])
        w.writerows(berichte)
    app.exitQgis()
    ok = sum(1 for b in berichte if b[1] == "ok")
    fehler = [b for b in berichte if b[1] == "fehler"]
    print(f"{ok} SLD erzeugt, {len(fehler)} Fehler, {len(svg_namen)} SVG-Dateien")
    for b in fehler:
        print("FEHLER", b[0], b[2])


if __name__ == "__main__":
    sys.exit(main())
