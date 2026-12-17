# -*- coding: utf-8 -*-
"""SE-Vorlagen der XPlanBox -> Mapfile-CLASS-Blöcke (Werkzeug).

Übersetzt die deegree-SE-Dateien (gitlab.opencode.de/diplanung/ozgxplanung,
xplansyn/default) deterministisch in Mapfile-CLASS-Blöcke — je Objektart eine
Datei unter mapserver/se_klassen/, die der Plan-OWS im Stil "mapfile" in den
LAYER-Block einhängt. Gegenüber dem SLD-Weg (STYLEITEM "sld://…") gewinnt
MapServer dabei die deegree-Erweiterungen zurück, die ein SLD nicht tragen
kann: sed:PerpendicularOffset (OFFSET), GraphicStroke-Abstände (GAP), Größen
in Metern (SIZEUNITS METERS), Strichmuster (PATTERN) und Halo-Beschriftung.

Die Umwandlung laeuft bei Katalog-Aktualisierungen von Hand, nicht zur
Laufzeit — das Ergebnis liegt im Repo. Aufruf:

    python se_nach_mapfile.py <se-ordner> <symbole-ordner> <ausgabe-ordner>

Beispiel (SE-Quellbestand, s. Doku):
    python se_nach_mapfile.py .../styles/xplansyn/default \\
        .../styles/xplansyn/symbols ../se_klassen
Der Ausgabeordner nimmt die CLASS-Dateien und das SYMBOLSET auf. Achtung bei
den IMAGE-Pfaden der .sym: MapServer loest sie gegen das Verzeichnis der
SYMBOLSET-Datei selbst auf, NICHT gegen den mappath des Mapfiles
(helper/vollvektoriell.py: KARTE_PFADE = mapserver/sld/). Gemessen an der
Fassung, die "symbols/<datei>" schrieb, bei mappath sld/:
"msPreloadSVGSymbol(): failed to load svg file .../se_klassen/symbols/...".
Die Symbole liegen mit den SLD-Dateien in mapserver/sld/symbols/; der RELATIVE
Pfad dorthin wird in symbole_schreiben() aus den beiden Ordnern berechnet
(os.path.relpath), weil die .sym in se_klassen/ liegt. Ein hartgeschriebener
Pfad gilt nur fuer eine Anordnung — er war die Ursache des Schadens.

Lizenzhinweis: die SE-Vorlagen stehen unter AGPL v3 (lat/lon); die erzeugten
CLASS-Dateien sind abgeleitete Werke und tragen den Herkunftsvermerk.
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

SE_NS_RE = re.compile(r"\{[^}]+\}")

# WellKnownName -> Symbolname im SYMBOLSET (siehe symbole_schreiben)
WKN_SYMBOL = {"circle": "xplan_circle", "triangle": "xplan_triangle",
              "square": "xplan_square", "cross": "xplan_cross", "x": "xplan_x"}


def k(el):
    return SE_NS_RE.sub("", el.tag)


def kind(el, name):
    for c in el:
        if k(c) == name:
            return c
    return None


def tied(el, name):
    """Text des ersten Kind-Elements mit dem Namen (beliebige Tiefe)."""
    for c in el.iter():
        if k(c) == name:
            return (c.text or "").strip()
    return None


def svg_para(el, name):
    for p in el.iter():
        if k(p) == "SvgParameter" and p.get("name") == name:
            return (p.text or "").strip()
    return None


def farbe(hexwert, opacity=None):
    """#rgb/#rrggbb + optional 0..1 -> MapServer-Farbe und OPACITY."""
    if not hexwert:
        return None, None
    h = hexwert.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    op = None
    if opacity is not None:
        try:
            op = int(round(float(opacity) * 100))
        except ValueError:
            op = None
    return "#%s" % h.lower(), op


# ---------------------------------------------------------------------------
# Filter -> EXPRESSION
# ---------------------------------------------------------------------------

def bedingungen(ogc_filter):
    """MapServer-EXPRESSION-Teile einer ogc:Filter-Struktur, oder None,
    wenn die Struktur etwas enthält, das wir nicht abbilden können."""
    if ogc_filter is None:
        return None
    teil = _bedingung(ogc_filter)
    return teil


def _kinder(el, *namen):
    return [c for c in el if k(c) in namen]


def _grenzwert(el, name):
    """Zahl eines ogc:LowerBoundary/UpperBoundary.

    Der Wert steckt nicht im Boundary-Element selbst, sondern in dessen
    ogc:Literal-Kind — tied() liefert deshalb nur Whitespace und schrieb bisher
    eine leere Vergleichszahl ('("[feld]" >=  AND ...)'), die MapServer nicht
    parst und die damit die ganze Ebene entlaesst."""
    for grenze in el.iter():
        if k(grenze) != name:
            continue
        for wert in grenze.iter():
            if k(wert) == "Literal" and (wert.text or "").strip():
                return (wert.text or "").strip()
        return None
    return None


def _vergleich(el):
    namen = _kinder(el, "PropertyName")
    op = k(el)
    # Geometriefunktionen (IsPoint/IsCurve/IsLine/IsSurface) werden nicht
    # Teil der EXPRESSION — sie wandern als Geometrie-Suffix in den
    # Regelnamen und werden zur Laufzeit gegen den Ebenentyp geprueft.
    for seite in el.iter():
        if k(seite) == "Function" and (seite.get("name") or "").lower() in (
                "ispoint", "iscurve", "isline", "issurface"):
            return "SKIP"
    # PropertyIsNull und PropertyIsBetween fuehren — anders als die uebrigen
    # Vergleichsarten — kein direktes ogc:Literal. Stünde die Vorpruefung auf
    # ein Feld und ein Literal vor diesen Zweigen, fielen beide darin durch
    # und trafen ihren eigenen Zweig nie. Gemessen an den SE-Vorlagen der
    # XPlanBox kostet das 118 von 1037 Regeln mit Filter ihren GESAMTEN
    # Ausdruck: _bedingung verwirft bei And/Or schon ein einziges None, und
    # eine CLASS ohne EXPRESSION trifft bei MapServer ALLES — die 18 Regeln von
    # FP_BebauungsFlaeche zeichneten den Plan einfärbig, weil die erste
    # ("Wohnbauflaeche") fortan auf jedes Objekt passte.
    if op == "PropertyIsNull":
        if len(namen) != 1:
            return None
        feld = re.sub(r"^\w+:", "", (namen[0].text or "").strip())
        if feld == "xpPlanType":
            return "SKIP"  # Planart-Schutz, keine Fachbedingung
        return '("[%s]" IS NULL)' % feld
    if op == "PropertyIsBetween":
        unten = _grenzwert(el, "LowerBoundary")
        oben = _grenzwert(el, "UpperBoundary")
        if len(namen) != 1 or unten is None or oben is None:
            return None
        feld = re.sub(r"^\w+:", "", (namen[0].text or "").strip())
        # Die Vergleichszahlen muessen in Anfuehrungszeichen. Ein einzelner
        # unzitiierter Zahlenvergleich parst in MapServer 8.4 nicht einmal
        # allein: '("[f]" >= 2000)' fiel mit "msEvalExpression: Expression
        # parser error", '("[f]" >= "2000")' parst. Die zitierte Form ist auf
        # den echten Daten bedeutungsgleich mit der Aufzaehlung derselben
        # Werte — gemessen an FP_BebauungsFlaeche des Wuppertaler FPlan
        # (Spalte besondereArtDerBaulNutzung, MEDIUMINT, im Bereich 2000..4000
        # liegen die Werte 2000 und 2100): Between 2000..4000 und die Kette
        # "= 2000 OR = 2100" liefern beide 1587 Pixel, Between 1500..1600 und
        # die Kette ueber 1500/1550/1600 beide 12244 Pixel. Ein einzelner
        # unparbarer Ausdruck entlaesst die ganze Ebene — die Between-Regeln
        # der Vorlagen kosteten also jeweils die ganze Objektart.
        unten, oben = unten.strip('"\''), oben.strip('"\'')
        if '"' in unten or '"' in oben:
            return None  # nicht darstellbar, ohne die Expression zu brechen
        return '("[{f}]" >= "{u}" AND "[{f}]" <= "{o}")'.format(
            f=feld, u=unten, o=oben)
    werte = _kinder(el, "Literal")
    if len(namen) != 1 or len(werte) != 1:
        return None  # unuebersetzbare Fachbedingung
    feld = re.sub(r"^\w+:", "", (namen[0].text or "").strip())
    wert = (werte[0].text or "").strip()
    if feld == "xpPlanType":
        return "SKIP"
    if op == "PropertyIsEqualTo":
        return '("[%s]" = "%s")' % (feld, wert)
    if op == "PropertyIsNotEqualTo":
        return '("[%s]" != "%s")' % (feld, wert)
    if op == "PropertyIsLike":
        muster = (werte[0].text or "").strip()
        wc = el.get("wildCard") or "%"
        sc = el.get("singleChar") or "_"
        if wc != "%" or sc != "_":
            muster = muster.replace(wc, "%").replace(sc, "_")
        return '("[%s]" like "%s")' % (feld, muster)
    return None


def _bedingung(el):
    """EXPRESSION-Text, "SKIP" (nur Geometriefunktionen) oder None
    (unuebersetzbare Fachbedingung)."""
    op = k(el)
    if op == "Filter":
        kinder = list(el)
        return _bedingung(kinder[0]) if kinder else "SKIP"
    if op in ("And", "Or"):
        teile = [_bedingung(c) for c in el]
        if any(t is None for t in teile):
            return None
        ueber = [t for t in teile if t != "SKIP"]
        if not ueber:
            return "SKIP"
        klammer = " AND " if op == "And" else " OR "
        return "(" + klammer.join(ueber) + ")"
    if op == "Not":
        kinder = list(el)
        if len(kinder) != 1:
            return None
        t = _bedingung(kinder[0])
        if t is None:
            return None
        return "SKIP" if t == "SKIP" else ("NOT %s" % t)
    return _vergleich(el)


def geometrie_kuerzel(ogc_filter):
    """P/L/S/A aus IsPoint/IsCurve/IsLine/IsSurface-Bedingungen (wie erseuge)."""
    typen = set()
    for gle in el_iter(ogc_filter, "PropertyIsEqualTo"):
        fun = kind(gle, "Function")
        werte = [(w.text or "").strip().lower() for w in _kinder(gle, "Literal")]
        if fun is None or "true" not in werte:
            continue
        name = (fun.get("name") or "").lower()
        kuermel = {"ispoint": "P", "iscurve": "L", "isline": "L",
                   "issurface": "S"}.get(name)
        if kuermel:
            typen.add(kuermel)
    return "".join(sorted(typen)) or "A"


def el_iter(el, name):
    if el is None:
        return []
    return [c for c in el.iter() if k(c) == name]


def feldnamen(el):
    """Alle in Filtern genannten Datenfelder (für die Laufzeit-Prüfung)."""
    felder = set()
    for prop in el_iter(el, "PropertyName"):
        name = re.sub(r"^\w+:", "", (prop.text or "").strip())
        if name and name != "position" and name != "xpPlanType":
            felder.add(name)
    return felder


# ---------------------------------------------------------------------------
# Symbolizer -> STYLE
# ---------------------------------------------------------------------------

def _graphic_style(graphic, versatz, geometrie_typ):
    """STYLE-Dict aus einem Graphic (Mark oder ExternalGraphic)."""
    style = {}
    mark = kind(graphic, "Mark")
    eg = kind(graphic, "ExternalGraphic")
    if mark is not None:
        wkn = (tied(mark, "WellKnownName") or "circle").lower()
        style["SYMBOL"] = WKN_SYMBOL.get(wkn, "xplan_circle")
        fill = kind(mark, "Fill")
        if fill is not None:
            c, o = farbe(svg_para(fill, "fill"), svg_para(fill, "fill-opacity"))
            if c:
                style["COLOR"] = c
            if o is not None:
                style["OPACITY"] = o
    elif eg is not None:
        res = kind(eg, "OnlineResource")
        href = None
        for a, v in (res.attrib.items() if res is not None else []):
            if a.endswith("href"):
                href = v.replace("\\", "/")
        if not href or "symbols/" not in href:
            return None
        datei = href.split("symbols/", 1)[1]
        if "todo" in datei or not datei.lower().endswith((".svg", ".png", ".jpg")):
            return None
        stil = re.sub(r"[^a-z0-9]", "_", os.path.splitext(os.path.basename(datei))[0]).lower()
        style["SYMBOL"] = "svg_%s" % stil
        style["DATEI"] = datei  # für SYMBOLSET-Prüfung
    else:
        return None
    groesse = tied(graphic, "Size")
    if groesse:
        style["SIZE"] = groesse
    rotation = tied(graphic, "Rotation")
    if rotation:
        try:
            # SE: Grad gegen den Uhrzeigersinn, MapServer: im Uhrzeigersinn
            style["ANGLE"] = str(-float(rotation))
        except ValueError:
            pass
    if versatz is not None:
        style["OFFSET"] = "%s -99" % versatz
    return style


def _stroke_style(stroke):
    """STYLE-Dict aus einem Stroke: entweder Linienparameter oder GraphicStroke."""
    gs = kind(stroke, "GraphicStroke")
    if gs is not None:
        graphic = kind(gs, "Graphic")
        if graphic is None:
            return None
        style = _graphic_style(graphic, None, None)
        if style is None:
            return None
        size = style.get("SIZE")
        gap = tied(gs, "Gap")
        if size and gap:
            try:
                style["GAP"] = str(-(float(size) + float(gap)))
            except ValueError:
                pass
        return style
    style = {}
    c, o = farbe(svg_para(stroke, "stroke"), svg_para(stroke, "stroke-opacity"))
    if c:
        style["OUTLINECOLOR"] = c
    if o is not None:
        style["OPACITY"] = o
    width = svg_para(stroke, "stroke-width")
    if width:
        style["WIDTH"] = width
    cap = svg_para(stroke, "stroke-linecap")
    if cap:
        style["LINECAP"] = cap.upper()
    join = svg_para(stroke, "stroke-linejoin")
    if join:
        # die SE-Vorlagen schreiben "mitre", MapServer kennt nur "miter"
        style["LINEJOIN"] = "MITER" if join.lower() in ("mitre", "miter") else join.upper()
    dash = svg_para(stroke, "stroke-dasharray")
    if dash:
        try:
            tokens = [float(t) for t in dash.split()]
            if not tokens:
                raise ValueError
            if len(tokens) % 2:
                # MapServer-PATTERN erwartet Paare (Strich Lücke); ein
                # ungerades CSS-Muster wiederholt sich (1 -> 1 1)
                tokens = tokens * 2
            muster = " ".join(str(t) for t in tokens)
            style["PATTERN"] = muster
        except ValueError:
            pass
    return style or None


def symbolizer_stile(regel):
    """(STYLE-Liste, Label-Dict oder None, meter_flag) einer SE-Regel."""
    stile, label, meter = [], None, False
    for sym in regel:
        typ = k(sym)
        if typ not in ("PolygonSymbolizer", "LineSymbolizer",
                       "PointSymbolizer", "TextSymbolizer"):
            continue
        if (sym.get("uom") or "").lower() == "meter":
            meter = True
        versatz = None
        po = kind(sym, "PerpendicularOffset")
        if po is not None:
            versatz = (po.text or "").strip() or None
        if typ == "TextSymbolizer":
            label = _label(sym)
            continue
        fuellung = kind(sym, "Fill")
        stroke = kind(sym, "Stroke")
        graphic = kind(sym, "Graphic")
        if typ == "PointSymbolizer" and graphic is not None:
            st = _graphic_style(graphic, versatz, typ)
            if st:
                stile.append(st)
            continue
        if fuellung is not None:
            st = {}
            c, o = farbe(svg_para(fuellung, "fill"), svg_para(fuellung, "fill-opacity"))
            if c:
                st["COLOR"] = c
            if o is not None:
                st["OPACITY"] = o
            if st:
                stile.append(st)
        if stroke is not None:
            st = _stroke_style(stroke)
            if st:
                if versatz and "OFFSET" not in st:
                    st["OFFSET"] = "%s -99" % versatz
                stile.append(st)
        elif typ == "LineSymbolizer" and graphic is not None:
            st = _graphic_style(graphic, versatz, typ)
            if st:
                stile.append(st)
    return stile, label, meter


def _label(sym):
    feld = None
    lab = kind(sym, "Label")
    if lab is not None:
        prop = kind(lab, "PropertyName")
        if prop is not None:
            feld = re.sub(r"^\w+:", "", (prop.text or "").strip())
    if not feld or feld == "position":
        return None
    out = {"TEXT": "[%s]" % feld, "TYPE": "TRUETYPE"}
    # Schriftnamen der Vorlagen (Arial/Sans-Serif) auf die mitgelieferten
    # Fonts des FONTSET abbilden; fett nur bei font-weight bold
    gewicht = (svg_para(sym, "font-weight") or "").lower() if kind(sym, "Font") is not None else ""
    out["FONT"] = "arialbold" if gewicht == "bold" else "arial"
    groesse = svg_para(sym, "font-size") if kind(sym, "Font") is not None else None
    if groesse:
        try:
            # SE-Groessen stehen in Metern (Druck); auf dem Schirm unterhalb
            # ~8 Einheiten unleserlich — Mindestgroese (wie der SLD-Weg mit
            # seinem festen 16-px-Symbol es tut)
            out["SIZE"] = "%s" % max(float(groesse), 8.0)
        except ValueError:
            out["SIZE"] = groesse
    else:
        out["SIZE"] = "10"
    fill = kind(sym, "Fill")
    if fill is not None:
        c, o = farbe(svg_para(fill, "fill"), svg_para(fill, "fill-opacity"))
        if c:
            out["COLOR"] = c
        if o is not None:
            out["OPACITY"] = o
    halo = kind(sym, "Halo")
    if halo is not None:
        radius = tied(halo, "Radius")
        hf = kind(halo, "Fill")
        if radius and hf is not None:
            c, _o = farbe(svg_para(hf, "fill"), None)
            if c:
                out["OUTLINECOLOR"] = c
                out["OUTLINEWIDTH"] = radius
    disp = kind(sym, "Displacement")
    if disp is not None:
        dx = tied(disp, "DisplacementX")
        dy = tied(disp, "DisplacementY")
        if dx is not None and dy is not None:
            try:
                # SE y zeigt nach oben, MapServer-OFFSET y nach unten
                out["OFFSET"] = "%s %s" % (dx, -float(dy))
            except ValueError:
                pass
    return out


# ---------------------------------------------------------------------------
# Regeln -> CLASS
# ---------------------------------------------------------------------------

def klassen(se_datei):
    """[dict] der CLASS-Blöcke einer SE-Datei; None wenn unübersetzbar."""
    wurzel = ET.parse(se_datei).getroot()
    ftn = tied(wurzel, "FeatureTypeName")
    if not ftn:
        return None
    objekt = re.sub(r"^\w+:", "", ftn)
    klassen_ = []
    for nr, regel in enumerate(c for c in wurzel if k(c) == "Rule"):
        filter_el = kind(regel, "Filter")
        expr = _bedingung(filter_el) if filter_el is not None else None
        if expr == "SKIP":
            expr = None  # nur Geometriefunktionen — Regel ohne EXPRESSION
        elif filter_el is not None and expr is None:
            # Fachbedingung, die wir nicht abbilden koennen. Die Regel darf
            # nicht ohne Ausdruck bleiben: eine CLASS ohne EXPRESSION trifft
            # bei MapServer ALLES und verdeckt als erste passende Klasse alle
            # nachfolgenden Regeln derselben Objektart.
            continue
        stile, label, meter = symbolizer_stile(regel)
        if not stile and label is None:
            continue
        titel = tied(regel, "Title") or "%s_%d" % (objekt, nr)
        klasse = {
            "name": titel,
            "expression": expr,
            "styles": stile,
            "label": label,
            "meter": meter,
            "geometrie": geometrie_kuerzel(filter_el),
            "felder": feldnamen(filter_el),
        }
        maxd = tied(regel, "MaxScaleDenominator")
        mind = tied(regel, "MinScaleDenominator")
        if maxd:
            klasse["maxscaledenom"] = maxd
        if mind:
            klasse["minscaledenom"] = mind
        klassen_.append(klasse)
    return {"objekt": objekt, "klassen": klassen_}


# ---------------------------------------------------------------------------
# Mapfile-Ausgabe
# ---------------------------------------------------------------------------

def class_text(klasse, index, meter):
    """CLASS-Block-Text.

    Die METADATA-Schluessel se_geometrie, se_felder und se_sizeunits sind
    keine MapServer-Steuerung, sondern Herkunftsvermerke fuer den
    Mapfile-Generator (helper/vollvektoriell.py): er verwirft zur Laufzeit
    Regeln, deren Geometrie nicht zum Ebenentyp passt oder deren
    Filterfelder die Daten nicht fuehren — eine Class-Expression auf ein
    fehlendes Attribut lehnt MapServer naemlich mit "Invalid Field name" ab
    und der ganze Layer zeichnet nicht mehr (gemessen MapServer 8.4)."""
    zeilen = ['  CLASS']
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", klasse["name"]).strip("_")
    zeilen.append('    NAME "%s_%s_g%s_%d"' % (
        slug, "".join(sorted(klasse["felder"]))[:20] or "immer",
        klasse["geometrie"], index))
    zeilen.append('    METADATA')
    zeilen.append('      "se_geometrie" "%s"' % klasse["geometrie"])
    zeilen.append('      "se_felder" "%s"' % ",".join(sorted(klasse["felder"])))
    zeilen.append('      "se_sizeunits" "%s"' % ("METERS" if meter else "PIXELS"))
    zeilen.append('    END')
    if klasse["expression"]:
        zeilen.append('    EXPRESSION %s' % klasse["expression"])
    if klasse.get("minscaledenom"):
        zeilen.append('    MINSCALEDENOM %s' % klasse["minscaledenom"])
    if klasse.get("maxscaledenom"):
        zeilen.append('    MAXSCALEDENOM %s' % klasse["maxscaledenom"])
    for st in klasse["styles"]:
        zeilen.append("    STYLE")
        for schluessel in ("SYMBOL", "COLOR", "OUTLINECOLOR", "OPACITY",
                           "WIDTH", "SIZE", "GAP", "OFFSET", "ANGLE",
                           "LINECAP", "LINEJOIN"):
            if schluessel in st:
                wert = st[schluessel]
                # Aufzaehlungswerte (LINECAP/LINEJOIN/TYPE) duerfen nicht
                # stehen wie ein String: MapServer sucht dafuer ein IDENT,
                # ein zitiertes Token lehnt der Lexer ab
                # ("Parsing error near (BUTT)", gemessen MapServer 8.4)
                if schluessel in ("SYMBOL", "COLOR", "OUTLINECOLOR"):
                    zeilen.append('      %s "%s"' % (schluessel, wert))
                else:
                    zeilen.append("      %s %s" % (schluessel, wert))
        if "PATTERN" in st:
            zeilen.append("      PATTERN")
            zeilen.append("        %s" % st["PATTERN"])
            zeilen.append("      END")
        zeilen.append("    END")
    if klasse["label"]:
        zeilen.append("    LABEL")
        for schluessel in ("TEXT", "TYPE", "FONT", "SIZE", "POSITION",
                           "COLOR", "OUTLINECOLOR", "OUTLINEWIDTH", "OFFSET",
                           "OPACITY"):
            if schluessel in klasse["label"]:
                wert = klasse["label"][schluessel]
                if schluessel in ("TEXT", "FONT", "COLOR", "OUTLINECOLOR"):
                    zeilen.append('      %s "%s"' % (schluessel, wert))
                else:
                    zeilen.append("      %s %s" % (schluessel, wert))
        zeilen.append("      POSITION CC")
        zeilen.append("      MAXOVERLAPANGLE 360.0")
        zeilen.append("    END")
    zeilen.append("  END")
    return "\n".join(zeilen)


def symbole_schreiben(symbole_ordner, ausgabe):
    basis = """SYMBOLSET
  SYMBOL
    NAME "xplan_circle"
    TYPE ELLIPSE
    FILLED TRUE
    POINTS
      1 1
    END
  END
  SYMBOL
    NAME "xplan_triangle"
    TYPE VECTOR
    FILLED TRUE
    POINTS
      0 1
      0.5 0
      1 1
      0 1
    END
  END
  SYMBOL
    NAME "xplan_square"
    TYPE VECTOR
    FILLED TRUE
    POINTS
      0 0
      0 1
      1 1
      1 0
      0 0
    END
  END
  SYMBOL
    NAME "xplan_cross"
    TYPE VECTOR
    POINTS
      0 0.5
      1 0.5
    END
    POINTS
      0.5 0
      0.5 1
    END
  END
  SYMBOL
    NAME "xplan_x"
    TYPE VECTOR
    POINTS
      0 0
      1 1
    END
    POINTS
      0 1
      1 0
    END
  END
"""
    zeilen = [basis]
    # MapServer loest den IMAGE-Pfad einer SYMBOLSET gegen das Verzeichnis der
    # SYMBOLSET-Datei selbst auf, NICHT gegen den mappath des Maps. Gemessen an
    # der mitgefuehrten se_klassen/symbole_xplan.sym mit mappath sld/:
    #   msPreloadSVGSymbol(): Renderer error. failed to load svg file
    #     .../mapserver/se_klassen/symbols/abgrabungbs_sym.svg
    # Ein hartgeschriebenes "symbols/..." greift also nur, wenn die Bilder
    # neben der .sym liegen — die liegen aber mit den SLD-Dateien in sld/symbols/
    # (dorthin zeigen auch die xlink:href der SLDs, der Ordner kann nicht
    # umziehen). Deshalb der Weg aus dem Ausgabeordner heraus, aus dem Layout
    # berechnet und nicht geraten: fuer die mitgefuehrte Anordnung ergibt das
    # "../sld/symbols". Nach dem Fix zeichnet MapServer das SVG (gemessen 687 B
    # PNG gegen Abbruch vorher); vorher war der Schaden groesser als ein
    # fehlendes Symbol — ein nicht ladbares SVG wirft die gesamte Kartenanfrage.
    rel = os.path.relpath(symbole_ordner, ausgabe).replace(os.sep, "/")
    for pfad in sorted(glob.glob(os.path.join(symbole_ordner, "*.svg"))
                       + glob.glob(os.path.join(symbole_ordner, "*.png"))):
        name = os.path.basename(pfad)
        if "todo" in name:
            continue
        stil = re.sub(r"[^a-z0-9]", "_", os.path.splitext(name)[0]).lower()
        typ = "SVG" if name.lower().endswith(".svg") else "PIXMAP"
        zeilen.append('  SYMBOL\n    NAME "svg_%s"\n    TYPE %s\n    IMAGE "%s/%s"\n  END'
                      % (stil, typ, rel, name))
    zeilen.append("END")
    with open(os.path.join(ausgabe, "symbole_xplan.sym"), "w",
              encoding="utf-8") as f:
        f.write("\n".join(zeilen) + "\n")


def main(se_ordner, symbole_ordner, ausgabe):
    os.makedirs(ausgabe, exist_ok=True)
    symbole_schreiben(symbole_ordner, ausgabe)
    # Vorhandene Symbole für die Referenzprüfung
    vorhanden = {os.path.basename(p) for p in
                 glob.glob(os.path.join(symbole_ordner, "*"))}
    # Objektarten kommen in mehreren Planart-Ordnern vor (bp/ und so/ stylen
    # dieselbe Art) — CLASS-Blöte je Objektart sammeln und pro Regel-Namen
    # entduplizieren.
    gesammelt = {}
    verworfen = 0
    for se_datei in sorted(glob.glob(os.path.join(se_ordner, "*", "*.xml"))):
        try:
            daten = klassen(se_datei)
        except ET.ParseError:
            daten = None
        if not daten or not daten["klassen"]:
            verworfen += 1
            continue
        # Regeln, die auf fehlende Symboldateien zeigen, einzeln entfernen
        regeln = gesammelt.setdefault(daten["objekt"], [])
        namen = {klasse["name"] for klasse in regeln}
        for klasse in daten["klassen"]:
            kaputt = any("DATEI" in st and st["DATEI"] not in vorhanden
                         for st in klasse["styles"])
            if kaputt or klasse["name"] in namen:
                continue
            namen.add(klasse["name"])
            regeln.append(klasse)
    gezehlt = 0
    for objekt, regeln in sorted(gesammelt.items()):
        if not regeln:
            verworfen += 1
            continue
        meter = any(klasse["meter"] for klasse in regeln)
        text = ["# erzeugt aus den SE-Vorlagen der XPlanBox — Herkunft: "
                "xplan-webservices (lat/lon), AGPL v3",
                "# SIZEUNITS: %s" % ("METERS" if meter else "PIXELS")]
        for i, klasse in enumerate(regeln):
            text.append(class_text(klasse, i, meter))
        ziel = os.path.join(ausgabe, "%s.map" % objekt)
        with open(ziel, "w", encoding="utf-8") as f:
            f.write("\n".join(text) + "\n")
        gezehlt += 1
    print("CLASS-Dateien: %d, verworfen: %d -> %s" % (gezehlt, verworfen, ausgabe))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
