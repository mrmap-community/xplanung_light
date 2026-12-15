# -*- coding: utf-8 -*-
"""Wandelt die SE-Stildateien (deegree, OGC SE 1.1.0) des XPlanBox-Projekts
in SLD 1.1.0 um, wie MapServer >= 8.2 es ueber STYLEITEM "sld://..." liest.

Umgang mit SE-Besonderheiten (bewusste Naeherungen, siehe Bericht):
- Attributfilter (xplan:typ, xplan:stylesheetId, xplan:skalierung, ...) entfallen:
  diese Felder existieren nicht in den OGR-GML-Layer-Attributen, die MapServer
  bedient. Pro Objektart wird die erste Regel mit nutzbaren Symbolizierern
  zur Darstellung; dekorative Zusatzregeln (Schraffuren, Typ-Varianten) entfallen.
- GraphicStroke (Dreiecksschraffur am Rand) entfaellt, dafuer bleibt die einfache Kontur.
- sed:PerpendicularOffset entfaellt.
- Groessen mit Ausdruecken (Mul/ScaleDenominator) werden auf 6 px fest gesetzt.
- SE-Strichbreiten stehen in Metern (uom=meter) und waeren in einem WMS in
  25832 unsichtbar; sie werden auf 1..10 px begrenzt.
- TextSymbolizer der SE-Dateien fuehren leere Etiketten (deegree zieht den Text
  aus xplan:schriftinhalt) und entfallen.

Aufruf:  python se_nach_sld.py <se-ordner> <symbole-ordner> <ziel-ordner>
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

SE_NS = "http://www.opengis.net/se"


def k(el):
    """Elementname ohne Namensraum."""
    return re.sub(r"\{[^}]+\}", "", el.tag)


def find(el, name):
    for c in el.iter():
        if k(c) == name:
            return c
    return None


def kind(el, name):
    """Erstes direktes Kind mit dem Namen (kein Durchsuchen von Enkeln)."""
    for c in el:
        if k(c) == name:
            return c
    return None


def externe_grafik(grafik_el):
    """Pfad unter symbols/ aus einer ExternalGraphic, sonst None.

    Die SE-Dateien verweisen wie '../../symbols/RROP/RROP_S_Wassersport.svg';
    der Teil hinter 'symbols/' bleibt erhalten, damit Unterordner nicht
    verloren gehen.
    """
    eg = kind(grafik_el, "ExternalGraphic")
    if eg is None:
        return None
    res = kind(eg, "OnlineResource")
    if res is None:
        return None
    for a, v in res.attrib.items():
        if a.endswith("href"):
            v = v.replace("\\", "/")
            if "symbols/" in v:
                return v.split("symbols/", 1)[1]
            return os.path.basename(v)
    return None


def svg_param(el, name):
    """SvgParameter/CssParameter-Kind mit gegebenem Namen finden."""
    if el is None:
        return None
    for c in el:
        if k(c) in ("SvgParameter", "CssParameter") and c.get("name") == name:
            return (c.text or "").strip()
    return None


def zahl(text, standard=None):
    try:
        return float(text)
    except (TypeError, ValueError):
        return standard


def regel_stil(regel):
    """Aus einer SE-Regel die nutzbaren SLD-Bestandteile ziehen."""
    stil = {"fill": None, "fill_op": None, "fill_muster": None,
            "stroke": None, "stroke_op": None,
            "stroke_w": None, "dash": None, "graphic": None, "punkt_groesse": None,
            "polygon": False, "linie": False, "punkt": False,
            "verworfen": []}
    for sym in regel:
        typ = k(sym)
        if typ == "PolygonSymbolizer":
            stil["polygon"] = True
            fill = kind(sym, "Fill")
            if fill is not None:
                farbe = svg_param(fill, "fill")
                if farbe:
                    stil["fill"], stil["fill_op"] = farbe, svg_param(fill, "fill-opacity") or "1"
                else:
                    muster_grafik = kind(fill, "Graphic")
                    if muster_grafik is not None:
                        datei = externe_grafik(muster_grafik)
                        if datei:
                            stil["fill_muster"] = datei
            stroke = kind(sym, "Stroke")
            if stroke is not None:
                # GraphicStroke (Schraffur) kann MapServer nicht: einfache Kontur reicht
                if kind(stroke, "GraphicStroke") is not None and svg_param(stroke, "stroke") is None:
                    stil["verworfen"].append("GraphicStroke")
                farbe = svg_param(stroke, "stroke")
                if farbe:
                    stil["stroke"] = farbe
                    stil["stroke_op"] = svg_param(stroke, "stroke-opacity") or "1"
                    stil["stroke_w"] = svg_param(stroke, "stroke-width")
                    stil["dash"] = svg_param(stroke, "stroke-dasharray")
        elif typ == "LineSymbolizer":
            stil["linie"] = True
            stroke = kind(sym, "Stroke")
            if stroke is not None:
                farbe = svg_param(stroke, "stroke")
                if farbe:
                    stil["stroke"] = farbe
                    stil["stroke_op"] = svg_param(stroke, "stroke-opacity") or "1"
                    stil["stroke_w"] = svg_param(stroke, "stroke-width")
                    stil["dash"] = svg_param(stroke, "stroke-dasharray")
        elif typ == "PointSymbolizer":
            stil["punkt"] = True
            graphic = kind(sym, "Graphic")
            if graphic is None:
                continue
            groesse = None
            for c in graphic:
                if k(c) == "Size":
                    groesse = zahl(c.text)
            stil["punkt_groesse"] = groesse if groesse and 1 <= groesse <= 64 else 6
            mark = kind(graphic, "Mark")
            if mark is not None:
                wkn = kind(mark, "WellKnownName")
                name = (wkn.text or "circle").strip().lower() if wkn is not None else "circle"
                name = {"x": "cross", "star": "circle"}.get(name, name)
                if name not in ("circle", "square", "triangle", "cross"):
                    name = "circle"
                fill = kind(mark, "Fill")
                farbe = svg_param(fill, "fill") if fill is not None else None
                stil["graphic"] = ("mark", name, farbe or "#000000",
                                   (svg_param(fill, "fill-opacity") or "1") if fill is not None else "1")
            else:
                datei = externe_grafik(graphic)
                if datei:
                    stil["graphic"] = ("extern", datei, None, None)
        elif typ == "TextSymbolizer":
            stil["verworfen"].append("TextSymbolizer")
    return stil


def stil_sld(stil, einzug):
    """SLD-Symbolizer-Stueck aus dem gesammelten Stil bauen."""
    e = " " * einzug
    zeilen = []
    if stil["polygon"] and (stil["fill"] or stil["fill_muster"] or stil["stroke"]):
        zeilen.append(e + "<sld:PolygonSymbolizer>")
        if stil["fill"] or stil["fill_muster"]:
            zeilen.append(e + "  <sld:Fill>")
            if stil["fill_muster"]:
                format_ = "image/svg+xml" if stil["fill_muster"].endswith(".svg") else "image/png"
                zeilen.append(e + "    <sld:Graphic>")
                zeilen.append(e + '      <sld:ExternalGraphic>')
                zeilen.append(e + '        <sld:OnlineResource xlink:type="simple" xlink:href="symbols/%s"/>'
                              % stil["fill_muster"])
                zeilen.append(e + "        <sld:Format>%s</sld:Format>" % format_)
                zeilen.append(e + "      </sld:ExternalGraphic>")
                zeilen.append(e + "    </sld:Graphic>")
            else:
                zeilen.append(e + '    <sld:CssParameter name="fill">%s</sld:CssParameter>' % stil["fill"])
                if stil["fill_op"]:
                    zeilen.append(e + '    <sld:CssParameter name="fill-opacity">%s</sld:CssParameter>' % stil["fill_op"])
            zeilen.append(e + "  </sld:Fill>")
        if stil["stroke"]:
            zeilen.append(e + "  <sld:Stroke>")
            zeilen.append(e + '    <sld:CssParameter name="stroke">%s</sld:CssParameter>' % stil["stroke"])
            if stil["stroke_op"]:
                zeilen.append(e + '    <sld:CssParameter name="stroke-opacity">%s</sld:CssParameter>' % stil["stroke_op"])
            w = zahl(stil["stroke_w"], 1.0) or 1.0
            zeilen.append(e + '    <sld:CssParameter name="stroke-width">%.1f</sld:CssParameter>'
                          % min(10.0, max(1.0, w)))
            if stil["dash"]:
                zeilen.append(e + '    <sld:CssParameter name="stroke-dasharray">%s</sld:CssParameter>' % stil["dash"])
            zeilen.append(e + "  </sld:Stroke>")
        zeilen.append(e + "</sld:PolygonSymbolizer>")
    if stil["linie"] and not stil["polygon"] and stil["stroke"]:
        zeilen.append(e + "<sld:LineSymbolizer>")
        zeilen.append(e + "  <sld:Stroke>")
        zeilen.append(e + '    <sld:CssParameter name="stroke">%s</sld:CssParameter>' % stil["stroke"])
        if stil["stroke_op"]:
            zeilen.append(e + '    <sld:CssParameter name="stroke-opacity">%s</sld:CssParameter>' % stil["stroke_op"])
        w = zahl(stil["stroke_w"], 1.0) or 1.0
        zeilen.append(e + '    <sld:CssParameter name="stroke-width">%.1f</sld:CssParameter>'
                      % min(10.0, max(1.0, w)))
        if stil["dash"]:
            zeilen.append(e + '    <sld:CssParameter name="stroke-dasharray">%s</sld:CssParameter>' % stil["dash"])
        zeilen.append(e + "  </sld:Stroke>")
        zeilen.append(e + "</sld:LineSymbolizer>")
    if stil["punkt"] and stil["graphic"]:
        art = stil["graphic"]
        zeilen.append(e + "<sld:PointSymbolizer>")
        zeilen.append(e + "  <sld:Graphic>")
        if art[0] == "mark":
            zeilen.append(e + "    <sld:Mark>")
            zeilen.append(e + "      <sld:WellKnownName>%s</sld:WellKnownName>" % art[1])
            zeilen.append(e + "      <sld:Fill>")
            zeilen.append(e + '        <sld:CssParameter name="fill">%s</sld:CssParameter>' % art[2])
            zeilen.append(e + '        <sld:CssParameter name="fill-opacity">%s</sld:CssParameter>' % art[3])
            zeilen.append(e + "      </sld:Fill>")
            zeilen.append(e + "    </sld:Mark>")
        else:
            format_ = "image/svg+xml" if art[1].endswith(".svg") else "image/png"
            zeilen.append(e + "    <sld:ExternalGraphic>")
            zeilen.append(e + '      <sld:OnlineResource xlink:type="simple" xlink:href="symbols/%s"/>' % art[1])
            zeilen.append(e + "      <sld:Format>%s</sld:Format>" % format_)
            zeilen.append(e + "    </sld:ExternalGraphic>")
        zeilen.append(e + "    <sld:Size>%s</sld:Size>" % stil["punkt_groesse"])
        zeilen.append(e + "  </sld:Graphic>")
        zeilen.append(e + "</sld:PointSymbolizer>")
    return "\n".join(zeilen)


def haupt_regel(regeln):
    """Erste Regel ohne Attributfilter, sonst die erste mit nutzbarem Stil."""
    beste = None
    for regel in regeln:
        stil = regel_stil(regel)
        nutzbar = ((stil["polygon"] and (stil["fill"] or stil["fill_muster"] or stil["stroke"]))
                   or (stil["linie"] and stil["stroke"])
                   or (stil["punkt"] and stil["graphic"]))
        if not nutzbar:
            continue
        filter_el = find(regel, "Filter")
        ohne_attributfilter = True
        if filter_el is not None:
            for el in filter_el.iter():
                if k(el) == "PropertyName":
                    eigenschaft = (el.text or "")
                    if "position" not in eigenschaft:  # Geometrie-Verweis ist okay
                        ohne_attributfilter = False
                if k(el) in ("PropertyIsLike",):
                    ohne_attributfilter = False
        if ohne_attributfilter:
            return stil
        if beste is None:
            beste = stil
    return beste


KOPF = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Aus SE (XPlanBox, deegree) erzeugt mit se_nach_sld.py — Naeherung,
     siehe Kopfzeile des Werkzeugs. Lizenz der Vorlagen: AGPL v3 (lat/lon). -->
<sld:StyledLayerDescriptor version="1.1.0"
    xmlns:sld="http://www.opengis.net/sld"
    xmlns:ogc="http://www.opengis.net/ogc"
    xmlns:xlink="http://www.w3.org/1999/xlink">
'''
FUSS = '''</sld:StyledLayerDescriptor>
'''


def named_layer(objekt, regel_stueck):
    """Ein NamedLayer pro Objektart.

    Wichtig: MapServer waehlt beim STYLEITEM "sld://" den NamedLayer dessen
    <sld:Name> dem Layernamen entspricht; die FeatureTypeStyle-Namen spielen
    keine Rolle. Laegen alle Objektarten in einem NamedLayer, bekame jeder
    Layer alle Regeln aller Objektarten als Klassen und die zuletzt gezeichnete
    Regel wuerde das Bild bestimmen.
    """
    return "\n".join([
        '  <sld:NamedLayer>',
        '    <sld:Name>%s</sld:Name>' % objekt,
        '    <sld:UserStyle>',
        '      <sld:FeatureTypeStyle>',
        '        <sld:Name>%s</sld:Name>' % objekt,
        '        <sld:FeatureTypeName>%s</sld:FeatureTypeName>' % objekt,
        regel_stueck,
        '      </sld:FeatureTypeStyle>',
        '    </sld:UserStyle>',
        '  </sld:NamedLayer>',
    ])


def main(se_ordner, symbole_ordner, ziel_ordner):
    os.makedirs(ziel_ordner, exist_ok=True)
    bericht = []
    alle_fts = []
    for planart in sorted(os.listdir(se_ordner)):
        ordner = os.path.join(se_ordner, planart)
        if not os.path.isdir(ordner):
            continue
        stuecke = []
        for pfad in sorted(glob.glob(os.path.join(ordner, "*.xml"))):
            wurzel = ET.parse(pfad).getroot()
            ftn = find(wurzel, "FeatureTypeName")
            if ftn is None:
                continue
            objekt = re.sub(r"^\w+:", "", (ftn.text or "").strip())
            regeln = [c for c in wurzel.iter() if k(c) == "Rule"]
            stil = haupt_regel(regeln)
            if stil is None:
                bericht.append("%-45s KEINE nutzbare Regel (%d Regeln)" % (objekt, len(regeln)))
                continue
            maxsd = find(wurzel, "MaxScaleDenominator")
            titel_el = find(wurzel, "Title")
            titel = (titel_el.text or "").strip() if titel_el is not None else objekt
            teil = ["        <sld:Rule>",
                    "          <sld:Name>%s</sld:Name>" % os.path.basename(pfad)[:-4],
                    "          <sld:Title>%s</sld:Title>" % titel]
            if maxsd is not None and zahl(maxsd.text):
                teil.append("          <sld:MaxScaleDenominator>%s</sld:MaxScaleDenominator>" % maxsd.text.strip())
            teil.append(stil_sld(stil, 10))
            teil.append("        </sld:Rule>")
            stuecke.append(named_layer(objekt, "\n".join(teil)))
            vermerk = []
            if stil["verworfen"]:
                vermerk.append("entfernt: " + ",".join(sorted(set(stil["verworfen"]))))
            bericht.append("%-45s %s" % (objekt, "; ".join(vermerk)))
        if stuecke:
            inhalt = KOPF + "\n".join(stuecke) + "\n" + FUSS
            ziel = os.path.join(ziel_ordner, planart + ".sld")
            with open(ziel, "w", encoding="utf-8") as f:
                f.write(inhalt)
            alle_fts.extend(stuecke)
            print("geschrieben: %s (%d Objektarten)" % (ziel, len(stuecke)))
    if alle_fts:
        with open(os.path.join(ziel_ordner, "xplanung.sld"), "w", encoding="utf-8") as f:
            f.write(KOPF + "\n".join(alle_fts) + "\n" + FUSS)
        print("geschrieben: %s (%d Objektarten gesamt)" % (os.path.join(ziel_ordner, "xplanung.sld"), len(alle_fts)))
    with open(os.path.join(ziel_ordner, "umwandlungsbericht.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(bericht) + "\n")
    print("Bericht: %d Eintraege" % len(bericht))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
