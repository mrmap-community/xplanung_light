#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Erzeugt aus den QGIS-QML-Zeichenvorschriften des xplan-reader die
CLASS-Dateien des Plan-OWS-Stils ``qml``.

Herkunft der Vorlagen
--------------------
`xplan-reader <https://plugins.qgis.org/plugins/xplan-reader/>`_ (Fassung
0.37.0, GPL v3, Quelle: kreis-viersen/xplan-reader) führt für 281 XPlanung-
Objektarten eine QML-Datei — je Objektart und Geometrieform eine
(``BP_GruenFlaeche_Flaeche.qml``). Die Dateien liegen **nicht** in diesem Repo;
für einen Neuberechnungslauf entpackt man das Plugin-Archiv und übergibt seinen
``styles``-Ordner:

    python3 mapserver/qml_klassen/qml_nach_mapfile.py <styles-ordner>

Die erzeugten ``.map``-Dateien, die SVG-Planzeichen und die SYMBOLSET sind
bestimmender Bestandteil des Stils und werden eingecheckt — zur Laufzeit
liest die App niemals QML (dasselbe Muster wie ``se_nach_mapfile.py`` für die
SE-Vorlagen der XPlanBox). Der zweite Aufrufparameter ist das Ausgabeverzeichnis
(für Probeläufe); CLASS-Dateien, ``symbole/`` und ``symbole_qml.sym`` gehen
alle dorthin.

Jede erzeugte Datei trägt einen Herkunftsvermerk auf die QML-Dateien, die zu
ihr beigetragen haben (je Geometrieform eine). Die Grunddarstellung
(``_grund.map``) ist davon ausgenommen: sie ist eigener Entwurf und nennt das
GPL-v3-Werk nicht als Vorlage. Der Vermerk ersetzt den Lizenztext — die Lizenz
pflegt das Repo, wie bei den SE-Vorlagen der XPlanBox im Stil ``mapfile``.

Füllung
-------
Eine QGIS-Füllung mit Alpha 0 ist „ungefüllt", eine **fehlende** Farboption
dagegen „zeichne in der Farbe des Containers" — die beiden sind zu
unterscheiden, sonst erbt eine durchsichtige Fläche eine Farbe. Auf ``COLOR``
folgt dann gar nichts: MapServer 8.4 lässt ein STYLE ohne ``COLOR`` ungefüllt
und zeichnet den Rand trotzdem (gemessen über blauem Untergrund: 8931 von
9801 px blau durch, 412 px Rand; mit ``COLOR 255 255 255`` waren es 1326 px
deckend weiß). Ein Schwarz-Rückfall ohne ``COLOR`` tritt **nicht** ein — den
gibt es nur bei ausdrücklichem ``COLOR 0 0 0``. ``OPACITY 0`` wäre der falsche
Weg: es trifft den ganzen STYLE und lässt auch den Rand verschwinden.

Halbtransparente Füllungen (10 von 149 Flächen-Vorlagen, z. B. SO_Wasserrecht
``0,123,206,153``) erreichen MapServer als Hexform ``COLOR "#007BCE99"``: die
vierte Ganzzahl (``COLOR 0 123 206 153``) lehnt der Parser ab (gemessen
``loadStyle(): Unknown identifier ... near (153)``), die Hexform mischt dagegen
über den Untergrund (gemessen ``"#0000FF80"`` über Gelb → (126,126,127);
HATCH-Linien ebenso → (253,126,0)). Bei ``OUTLINECOLOR`` **ignoriert** der
Renderer den Alphakanal (gemessen deckend (255,0,0) über Gelb) — Ränder
bleiben deshalb dreiteilig.

Was übersetzt wird — und was nicht
----------------------------------
Grundregel: ein Ausdruck, den MapServer 8.4 nicht parst, entlässt die **ganze**
Ebene (gemessen: ``msEvalExpression: Expression parser error``), und eine CLASS
ohne Ausdruck zeichnet **alles** (gemessen 10 630 B = Volldarstellung). Eine
Regel wird deshalb entweder ganz übernommen oder ganz verworfen, niemals
entkernt.

  try( X )                 -> ( X )        QGIS-Fehlerhülle, bricht die Grammatik
  "feld"[0] = 1            -> entfällt     das GeoPackage speichert skalar
  array_length("f") > 1    -> entfällt     dito
  "f" = array(1000, 2000)  -> entfällt     dito; ein ``array`` im Ausdruck liess
                                            MapServer 8.4 mit
                                            ``msEvalExpression: Expression
                                            parser error`` die ganze Anfrage
                                            entlassen (gemessen an
                                            BP_Wegerecht.map, 709 Stellen im
                                            Katalog)
  case when … end          -> entfällt     keine MapServer-Grammatik
  "f" > ''                 -> entfällt     Vergleich mit leerer Zeichenkette wird
                                           abgelehnt (yyparse(): Expression
                                           parser error)
  "feld" = 1000            -> ([feld] = 1000)   Attribut in eckigen Klammern,
                                           ganzer Ausdruck in Klammern — beides
                                           gemessen nötig

  "feld" = 'text'          -> ('[feld]' eq 'text')   ein zitiertes Feld mit
                                            zitiertem Wert: die einzige Form,
                                            die MapServer 8.4 für Text annimmt
                                            (gemessen; ``[feld] = 'text'`` ist
                                            ein Syntaxfehler und ``'[feld]' eq
                                            1000`` ohne Wertquote ein
                                            ``Invalid Field name``)
  "feld" is null           -> ('[feld]' eq '')   trifft in GPKG die Zeilen ohne
  "feld" is not null       -> ('[feld]' ne '')   Attributwert (gemessen: NULL
                                            und Leerstring; 1824 Stellen im
                                            Katalog, bisher verloren)

Die Vergleichswerte bleiben, wie die QML sie schreibt. Ob ``1000`` als Zahl oder
als Text verglichen werden muss, entscheiden die Daten: MapServer vergleicht
``=`` typstreng, und die Spaltentypen kennt erst das GeoPackage des Plans. Die
Anpassung passiert deshalb zur Laufzeit in
``helper.vollvektoriell._ausdruck_typgerecht``. Für die is-null-Vergleiche
eben dort: an Integer-Spalten wird ``('[feld]' eq '')`` zu ``[feld] = 0``
(gemessen ebenfalls NULL-treffend), weil ein zitiertes Feld mit leerem
Wertvergleich dort ``Invalid Field name`` meldet.

Maße
----
MapServer kennt ``SIZEUNITS`` **nur je Ebene, nicht je STYLE** (gemessen:
``loadStyle(): Unknown identifier. Parsing error near (SIZEUNITS)``). Die QML
mischen aber Einheiten: 474 Symbole messen in Millimetern, 334 in Kartenmaßen,
204 in beiden. Eine Ebene mit einer Einheit wäre für die eine Hälfte der
Vorschriften falsch, deshalb erzeugt der Konverter je Objektart und Geometrie
bis zu zwei CLASS-Gruppen und vermerkt die Einheit an jeder Regel
(``qml_sizeunits``). Der Mapfile-Bauer macht daraus zwei Ebenen — die zweite
trägt das Suffix ``_m``.

Planzeichen
-----------
``SvgMarker``-Ebenen führen ihr Bild als ``base64:``-Text in der QML; das wird
als SVG-Datei ausgepackt und in der SYMBOLSET geführt (IMAGE-Pfad relativ zur
``.sym``-Datei — die Regel, deren Gegenteil den #99-Schaden machte).
``MarkerLine`` wird ``SYMBOL`` mit ``GAP`` und ``ANGLE AUTO`` (gemessen: 2 812
Pixel mit Abstand statt 9 320 ohne), ``CentroidFill`` und ``PointPatternFill``
zeichnen das Zeichen auf dem Punktansatz der Ebene, weil MapServer Flächen
nicht mit Symbolen kachelt. Eine ``LinePatternFill``-Schraffur baut der
Konverter als ``STYLE SYMBOL`` mit einem ``TYPE HATCH``-Symbol der SYMBOLSET:
gemessen zeichnet MapServer 8.4 das nur auf Ebenen ohne ``SIZEUNITS``-Zeile
(mit ``INCHES``/``TRUE`` haengt der Renderer bei kleinen Werten, mit
ausdruecklichem ``FALSE`` bleibt die Zeichnung leer) — solche Klassen bekommen
die dritte Maszeinheit ``PIXEL``. ``SIZE`` ist dann der Linienabstand in
Pixeln, ``WIDTH`` die Staerke, ``ANGLE`` die Richtung wie in QGIS (0 =
waagerecht). ``distance_unit`` ``MapUnit`` (36 Regeln) bleibt unuebersetzbar:
Pixelabstand laesst sich nicht nachtraeglich in Kartenmasse umrechnen, ohne
den Massstab des einzelnen Renderlaufs zu kennen; ebenso Muster unter 1.5 px
Linienabstand (MapServer verschmilzt sie zur Deckflaeche).
"""
import base64
import collections
import hashlib
import html
import os
import re
import sys
import textwrap
import xml.etree.ElementTree as ET

HIER = os.path.dirname(os.path.abspath(__file__))
KLASSEN_DIR = HIER
# Dateiname der Grunddarstellung — denselben Namen liest der Mapfile-Bauer
# (helper.vollvektoriell.QML_GRUND_DATEI) fuer Objektarten ohne QML-Vorlage.
GRUND_DATEI = "_grund"

# Anhang der QML-Datei -> MapServer-Geometrie
GEOMETRIE = {"Flaeche": "POLYGON", "Linie": "LINESTRING", "Punkt": "POINT",
             "Text": "POINT"}
# MapServer-Geometrie -> Buchstabe im Herkunftsvermerk (wie im "mapfile"-Stil)
GEOMETRIE_BUCHSTABE = {"POLYGON": "S", "LINESTRING": "L", "POINT": "P"}

# QGIS-Ausdrücke ohne MapServer-Gegenstück. Ein Term mit einem dieser Wörter
# verwirft die Regel — jede "Reparatur" wäre eine eigene Behauptung über die
# Zeichenvorschrift.
VERWORFEN = re.compile(
    r"(?i)\b(array_length|array_agg|array|map_get|attribute_to_array|case|when|then|else|end"
    r"|isnull|intersects|overlay_|geometry|get_feature|aggregate"
    r"|string_to_array|to_string|format_date|now|layer_property)\b")
FELD_INDEX = re.compile(r'"[^"]*"\s*\[')            # "feld"[0] — Array-Zugriff
FELD = re.compile(r'"([A-Za-z_][A-Za-z0-9_]*)"')    # doppelzitierter Attributname
LEERER_VERGLEICH = re.compile(r"[=<>!]+\s*''")
# "feld" is (not) null — 1824 Stellen im xplan-reader-Katalog. MapServer 8.4
# kennt kein IS NULL (yyparse-Fehler, gemessen); die eq/ne-Formen treffen an
# OGR/GPKG nachweislich die Zeilen ohne Attributwert (NULL und Leerstring).
IS_NULL = re.compile(r'"([A-Za-z_][A-Za-z0-9_]*)"\s+is\s+not\s+null', re.I)
IS_NULL_NUR = re.compile(r'"([A-Za-z_][A-Za-z0-9_]*)"\s+is\s+null', re.I)
# "feld" = 'text' / "feld" <> 'text' — nur die eq/ne-Form mit zitiertem Feld
# parst und trifft (gemessen; [feld] = 'text' ist Syntaxfehler).
TEXT_VERGLEICH = re.compile(
    r'"([A-Za-z_][A-Za-z0-9_]*)"\s*(=|<>)\s*\'((?:[^\']|\'\')*)\'')
VERGLEICHSWORT = re.compile(r"(?i)\b(?:eq|ne|gt|lt|ge|le)\b")

# Container-Ebenen, die ihr Zeichenbild in einer verschachtelten <layer> tragen.
CONTAINER = {"CentroidFill", "PointPatternFill", "MarkerLine", "LinePatternFill",
             "SVGFill", "ShapeburstFill", "RasterMarkerFill"}
# Ebenen, deren Muster MapServer nicht bauen kann (Flächenkachlung, Schraffur).
NICHT_NACHBILDBAR = {"LinePatternFill", "SVGFill", "ShapeburstFill",
                     "RasterMarkerFill"}
# Stricharten, die QGIS ohne eigenes Muster angibt (gemessen: 48 von 735
# SimpleLine-Ebenen sind nicht solide, davon 30 ohne brauchbares customdash).
# Die Folgen entsprechen den QGIS-Defaults, in Millimetern wie die Linienbreite.
STRICHARTER = {"dash": "5;2", "dot": "1;2", "dash dot": "5;2;1;2",
               "dash dot dot": "5;2;1;2;1;2", "dashdot": "5;2;1;2",
               "dashdotdot": "5;2;1;2;1;2"}

# QGIS-Formnamen, die MapServer als Vektorsymbol nachbaut. Die letzten sechs
# sind Ersatz: halbiertes Quadrat, abgerundetes Quadrat, Schild, Parallelogramm,
# Pfeilspitze und gleichseitiges Dreieck (zusammen 12 von 554 Marker-Ebenen)
# gibt es als eigene Form nicht — sie ruecken auf die naechstliegende Figur,
# damit die Regel nicht ganz entfaellt.
MARKER_FORM = {"circle": "xplan_circle", "ellipse": "xplan_circle",
               "square": "xplan_square", "rectangle": "xplan_square",
               "cross": "xplan_square", "triangle": "xplan_triangle",
               "diamond": "xplan_triangle", "star": "xplan_triangle",
               "hexagon": "xplan_hexagon", "octagon": "xplan_octagon",
               "line": "xplan_line", "asterisk_fill": "xplan_line",
               "half_square": "xplan_square", "rounded_square": "xplan_square",
               "shield": "xplan_square", "parallelogram_left": "xplan_square",
               "filled_arrowhead": "xplan_triangle",
               "equilateral_triangle": "xplan_triangle"}

MM_AUF_ZOLL = 25.4
EINHEIT_KARTE = "RenderMetersInMapUnits"
# Schraffur (LinePatternFill der QML-Vorlagen): MapServer 8.4 zeichnet
# TYPE-HATCH-Symbole nur, wenn die Ebene die SIZEUNITS-Zeile gar nicht traegt
# (gemessen MapServer 8.4, Sonden /tmp/opencode/klassenfang/sonde_kalib*.py):
# ``SIZEUNITS INCHES`` oder ``TRUE`` lassen den Renderer bei kleinen SIZE-
# Werten endlos laufen (Hang), ein ausdrueckliches ``FALSE`` zeichnet gar
# nichts. Auf der maszeinheitlosen Ebene ist SIZE der Linienabstand in Pixeln
# (linear gemessen: 3, 6, 12, 24, 48 — Pitch 3..48 px) und WIDTH die
# Linienstaerke; ANGLE 0 malt waagerechte, 90 senkrechte Linien — dieselbe
# Richtungsauffassung wie QGIS. Unter SIZE 1.5 px verschmelzen die Linien zur
# Deckflaeche (gemessen: SIZE 1 = vollflaechig), deshalb die Untergrenze.
# Die Umrechnung der Vorlagen-Millimeter in Ausgabepixel folgt der
# QGIS-Referenz, nicht alter 72-dpi-Annahme: QGIS malt die LinePatternFill
# der Vorlagen mit der QgsMapSettings-Vorgabe 96 dpi. Gemessen an der
# Orangeschraffur von SO_SchutzgebietSonstigesRecht_Flaeche.qml
# (distance 2 MM): QGIS 10,47 px Scanabstand (lotrecht 7,4 px), MapServer
# mit 72/25,4 nur 8,04 px — sichtbar zu dicht; mit 96/25,4 10,67 px
# (Sonden /tmp/opencode/qmlsld/zeichne_dichte_qgis.py und
# /tmp/opencode/sonde_dichte_mapserver.py).
PIXEL_AUF_MM = 96.0 / 25.4          # QGIS-Referenz malt mit 96 dpi
SCHRAFFUR_SYMBOL = "qml_schraffur"
MIN_ABSTAND_PX = 1.5
# Groessenbestimmende Option je Ebenenklasse, dazu die Option ihrer Einheit
GROESSEN_OPTION = {"SimpleMarker": ("size", "size_unit"),
                   "SimpleLine": ("line_width", "line_width_unit"),
                   "SimpleFill": ("outline_width", "outline_width_unit"),
                   "SvgMarker": ("size", "size_unit"),
                   "FontMarker": ("size", "size_unit"),
                   "MarkerLine": ("interval", "interval_unit")}


# ------------------------------------------------------------- QML lesen ----

def qml_lesen(pfad):
    """(objektart, geometrie, regeln, symbole, beschriftung) aus einer QML-Datei.

    regeln: Liste (filter, symbolname, beschriftungstext); symbole: Name ->
    Element; beschriftung: Feldname der Aufschrift oder None."""
    wurzel = ET.parse(pfad).getroot()
    basis = os.path.basename(pfad)[:-4]
    teil = basis.rsplit("_", 1)
    if len(teil) != 2 or teil[1] not in GEOMETRIE:
        return None
    objektart, geometrie = teil[0], GEOMETRIE[teil[1]]

    renderer = wurzel.find(".//renderer-v2")
    regeln, symbole = [], {}
    if renderer is not None:
        typ = renderer.get("type")
        for symbol in renderer.findall(".//symbols/symbol"):
            symbole[symbol.get("name")] = symbol
        if typ == "RuleRenderer":
            for rule in renderer.findall(".//rules//rule"):
                regeln.append((rule.get("filter"), rule.get("symbol"),
                               rule.get("description") or rule.get("label") or ""))
        elif typ == "singleSymbol":
            # Die QML legt das Einzelzeichen wie beim Regelrenderer unter
            # symbols/ ab — ein Pfad singleSymbol/symbol liefert nichts
            # (gemessen: alle 73 singleSymbol-Dateien des xplan-reader).
            for kennung in symbole:
                regeln.append((None, kennung, ""))
        elif typ == "nullSymbol":
            regeln = []

    beschriftung = None
    settings = wurzel.find(".//labeling/settings")
    if settings is not None:
        for opt in settings.iter("Option"):
            if opt.get("name") == "field":
                beschriftung = (opt.get("value") or "").strip('"') or None
    return objektart, geometrie, regeln, symbole, beschriftung


# ------------------------------------------------------ Ausdruck uebersetzen

def _entpacken(text):
    """QML speichert Filter mehrfach HTML-entitzt und mit eingebetteten
    Zeilenumbrüchen (&#xa;); zweimal entpacken, dann einzeilig."""
    t = html.unescape(html.unescape(text))
    return t.replace("\r", " ").replace("\n", " ").strip()


def _klammern_balanciert(text):
    tiefe = 0
    for zeichen in text:
        if zeichen == "(":
            tiefe += 1
        elif zeichen == ")":
            tiefe -= 1
            if tiefe < 0:
                return False
    return tiefe == 0


def _try_entfernen(text):
    """try( X ) -> ( X ) und try( X, 'Ausfallwert' ) -> ( X ). Die QGIS-Huelle
    schluckt Auswertungsfehler; ihr Weglassen ist der einzige Weg, der keine
    Bedeutung erfindet. Den Ausfallwert nach dem Top-Level-Komma muss sie mit
    nehmen: sonst bliebe von try( "f" is NULL, '-' ) ein `,'-'` stehen, das
    die Expression unparbar macht (gemessen: mappyfile-lastfehler an
    BP_BaugebietsTeilFlaeche.map)."""
    vorher = None
    while vorher != text:
        vorher = text
        match = re.search(r"(?i)\btry\s*\(", text)
        if not match:
            break
        i, tiefe = match.end() - 1, 0
        while i < len(text):
            if text[i] == "(":
                tiefe += 1
            elif text[i] == ")":
                tiefe -= 1
                if tiefe == 0:
                    break
            i += 1
        if i >= len(text):
            return None
        inhalte = text[match.end():i]
        # alles ab dem ersten Komma auf dieser Klammer ebene ist der
        # Ausfallwert — ausserhalb von Klammern und Zeichenketten suchen
        klammer, j = 0, 0
        while j < len(inhalte):
            zeichen = inhalte[j]
            if zeichen in "\"'":
                ende = inhalte.find(zeichen, j + 1)
                if ende < 0:
                    return None
                j = ende + 1
                continue
            if zeichen == "(":
                klammer += 1
            elif zeichen == ")":
                klammer -= 1
            elif zeichen == "," and klammer == 0:
                break
            j += 1
        inhalte = inhalte[:j].strip()
        text = text[:match.start()] + "(" + inhalte + ")" + text[i + 1:]
    return text


def _terme(text, trenner):
    """Top-Level-Trennung von and/or — Klammern und Zeichenketten beachten."""
    teile, puff, tiefe, i = [], "", 0, 0
    while i < len(text):
        zeichen = text[i]
        if zeichen in "\"'":
            ende = text.find(zeichen, i + 1)
            if ende < 0:
                return None
            puff += text[i:ende + 1]
            i = ende + 1
            continue
        if zeichen == "(":
            tiefe += 1
        elif zeichen == ")":
            tiefe -= 1
            if tiefe < 0:
                return None
        if tiefe == 0:
            match = re.match(r"(?i)\b%s\b" % trenner, text[i:])
            if match:
                teile.append(puff)
                puff = ""
                i += match.end()
                continue
        puff += zeichen
        i += 1
    teile.append(puff)
    return [teil.strip() for teil in teile if teil.strip()]


def _attribut_klammern(text):
    """QML schreibt "feld" = 1000, MapServer verlangt [feld] = 1000.

    Gemessen an BP_BaugebietsTeilFlaeche: "feld" = 1000 -> 'loadClass(): Unknown
    identifier'; [feld] = 1000 ohne Klammern um den ganzen Ausdruck ->
    'getSymbol(): Symbol definition error' (MapServer liest es dann als Regex
    gegen den CLASSITEM); ([feld] = 1000) parst und zeichnet."""
    return re.sub(r'"([A-Za-z_][A-Za-z0-9_]*)"', r"[\1]", text)


def ausdruck_uebersetzen(filter_roh):
    """MapServer-Ausdruck oder None, wenn die Regel nicht uebernehmbar ist.

    Die Vergleichswerte bleiben unangetastet — welcher Spaltentyp in den Daten
    steht, weiss erst das GeoPackage des Plans (siehe
    helper.vollvektoriell._ausdruck_typgerecht)."""
    if not filter_roh or not filter_roh.strip():
        return None, ()
    text = _try_entfernen(_entpacken(filter_roh))
    if text is None or not _klammern_balanciert(text):
        return None, ()
    or_teile = _terme(text, "or")
    if not or_teile:
        return None, ()
    gelebte_or, felder = [], set()
    for or_teil in or_teile:
        gelebte_and = []
        for term in _terme(or_teil, "and") or []:
            unveraendert = term
            # is null / is not null und Textvergleiche in die von MapServer
            # 8.4 allein angenommene eq/ne-Form bringen (gemessen; siehe
            # Modul-Kopf). Die Felder stammen aus dem unveränderten Term —
            # im umgeschriebenen stünde der Wert 'abc' neben dem Feld.
            term = IS_NULL.sub(r"'[\1]' ne ''", term)
            term = IS_NULL_NUR.sub(r"'[\1]' eq ''", term)
            term = TEXT_VERGLEICH.sub(
                lambda m: "('[%s]' %s '%s')" % (
                    m.group(1), "eq" if m.group(2) == "=" else "ne",
                    m.group(3)), term)
            if VERWORFEN.search(term) or FELD_INDEX.search(term):
                continue
            if LEERER_VERGLEICH.search(term):
                continue
            if not (re.search(r"[=<>!]", term) or VERGLEICHSWORT.search(term)):
                continue                              # kein Vergleich
            im_term = FELD.findall(unveraendert)
            if not im_term:
                continue                              # Term ohne Attribut: zu vage
            gelebte_and.append(_attribut_klammern(term.strip()))
            felder.update(im_term)
        if gelebte_and:
            gelebte_or.append(" and ".join(gelebte_and))
    if not gelebte_or:
        return None, ()
    return "(" + " or ".join(gelebte_or) + ")", tuple(sorted(felder))


# ---------------------------------------------------------------- Symbole ----

def _option(ebene, name):
    for opt in ebene.iter("Option"):
        if opt.get("name") == name:
            return html.unescape(opt.get("value") or "")
    return None


def _qgis_farbe(wert):
    """'0,0,0,255,rgb:0,0,0,1' -> (0,0,0); None bei voller Transparenz.

    Eine halbtransparente Farbe (0 < Alpha < 255) kommt als Vierergruppe
    ``(r, g, b, a)`` zurueck — ``_farbe_text`` macht daraus die einzige Form,
    die MapServer 8.4 dafuer annimmt (gemessen, siehe Modul-Kopf)."""
    if not wert:
        return None
    teile = wert.split(",")
    try:
        rot, gruen, blau = (int(float(teile[0])), int(float(teile[1])),
                            int(float(teile[2])))
        deckkraft = int(float(teile[3])) if len(teile) > 3 else 255
    except (ValueError, IndexError):
        return None
    if deckkraft == 0:
        return None
    if deckkraft < 255:
        return (rot, gruen, blau, deckkraft)
    return (rot, gruen, blau)


def _farbe_text(farbe):
    """Die COLOR-Zeile einer (moeglichst halbtransparenten) Farbe.

    MapServer 8.4 lehnt die vierte Ganzzahl bei ``COLOR`` als Parserfehler ab
    (gemessen: ``loadStyle(): Unknown identifier ... near (128)``); die
    Hexform mit Alpha-AEndung dagegen mischt die Farbe ueber den Untergrund
    (gemessen: ``COLOR "#0000FF80"`` ueber Gelb ergibt (126,126,127) statt
    deckend Blau — dasselbe gilt fuer HATCH-Symbole, gemessen (253,126,0)
    statt deckend Rot). Deckende Farben bleiben bei der vertrauten Dreiergruppe."""
    if len(farbe) == 4:
        return '"#%02X%02X%02X%02X"' % farbe
    return " ".join(str(x) for x in farbe)


def _durchsichtig(ebene, name):
    """True, wenn die Option eine Farbe nennt, die vollstaendig durchsichtig
    ist (Alpha 0).

    Nicht dasselbe wie eine fehlende Option: die erbt die Farbe des Containers
    (siehe ebenen_des_symbols), Alpha 0 dagegen ist die Aussage der Vorlage —
    hier wird nichts gefuellt. Beides als "keine Farbe" zu melden, machte aus
    einer durchsichtigen Flaeche eine gefuellte.
    """
    wert = _option(ebene, name)
    if not wert:
        return False
    teile = wert.split(",")
    if len(teile) < 4:
        return False
    try:
        return int(float(teile[3])) == 0
    except ValueError:
        return False


def _zahl(ebene, name, standard=None):
    rohwert = _option(ebene, name)
    if rohwert is None:
        return standard
    try:
        return float(rohwert)
    except ValueError:
        return standard


def _einheit(ebene, klasse):
    """Die Masseeinheit einer Ebene: 'MM' oder 'KARTE' (Kartenmasse).

    QGIS-Standard ist Millimeter, deshalb gilt ein fehlender Eintrag als MM."""
    optionen = GROESSEN_OPTION.get(klasse)
    if not optionen:
        return "MM"
    einheit = _option(ebene, optionen[1]) or "MM"
    return "KARTE" if einheit == EINHEIT_KARTE else "MM"


def ebenen_des_symbols(symbol):
    """Die zeichnenden Ebenen eines Symbols: (klasse, ebene, notfallfarbe,
    enthaltender Container).

    Container (MarkerLine, LinePatternFill, CentroidFill, …) tragen ihr
    Zeichenbild als verschachtelte <layer>. Die innere SimpleLine hat dabei
    meist KEIN eigenes color-Option — sie zeichnet in der Farbe des Containers
    (gemessen an SO_Schienenverkehrsrecht_Flaeche.qml: fuenf Ebenen, davon vier
    SimpleLine ohne Farbe). Wer die Farbe am Kind sucht und ohne Farbe verwirft,
    laesst 50 Regeln dieser Plaene leer laufen."""
    if symbol is None:
        return
    notfall = None
    for ebene in symbol.iter("layer"):
        notfall = notfall or _qgis_farbe(_option(ebene, "color"))
    for ebene in symbol.findall("layer"):
        if ebene.get("enabled") == "0":
            continue
        klasse = ebene.get("class")
        if klasse in CONTAINER:
            eigene_farbe = _qgis_farbe(_option(ebene, "color"))
            for unter in ebene.iter("layer"):
                if unter is ebene or unter.get("enabled") == "0":
                    continue
                if unter.get("class") in ("SimpleFill", "SimpleLine",
                                          "SimpleMarker", "SvgMarker"):
                    yield (unter.get("class"), unter,
                           eigene_farbe or notfall, ebene)
            continue
        yield klasse, ebene, notfall, None


def _svg_auspacken(ebene, svg_sammlung):
    """base64-SVG eines SvgMarker als Datei; liefert die Kennung oder None."""
    quelle = _option(ebene, "name") or ""
    if not quelle.startswith("base64:"):
        return None
    try:
        text = base64.b64decode(quelle[len("base64:"):]).decode("utf-8", "replace")
    except Exception:
        return None
    if "<svg" not in text or svg_sammlung is None:
        return None
    kennung = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    svg_sammlung["qml_%s.svg" % kennung] = text
    return kennung


def _schraffur_farbe(container, notfall):
    """Farbe der Schraffurlinien: die des verschachtelten SimpleLine, sonst
    die des Containers, sonst die erste Farbe des Symbols — dieselbe
    Vererbung wie in ``ebenen_des_symbols`` (Zeichenbild im Container,
    Farbe meist am Kind). None, wenn gar keine Farbe zu finden ist."""
    for unter in container.iter("layer"):
        if (unter is not container and unter.get("enabled") != "0"
                and unter.get("class") == "SimpleLine"):
            return (_qgis_farbe(_option(unter, "line_color")
                                or _option(unter, "color"))
                    or _qgis_farbe(_option(container, "color")) or notfall)
    return None


def _schraffur_baubar(container, notfall):
    """Kann diese LinePatternFill-Ebene als HATCH-STYLE gebaut werden?

    Zwei Formen bleiben unuebersetzbar (Verlustbericht): ``distance_unit``
    ``MapUnit`` — ein Pixelabstand laesst sich ohne den Massstab des
    Renderlaufs nicht in Kartenmasse umrechnen — und Muster unter
    ``MIN_ABSTAND_PX``, die MapServer zur Deckflaeche verschmelzen laesst
    (gemessen: SIZE 1 = vollflaechig, SIZE 0.5 = unsichtbar)."""
    if (_option(container, "distance_unit") or "MM") != "MM":
        return False
    if _zahl(container, "distance", 0) * PIXEL_AUF_MM < MIN_ABSTAND_PX:
        return False
    return _schraffur_farbe(container, notfall) is not None


# QGIS-SimpleFill-Muster als MapServer-HATCH (ANGLE, SIZE in Ausgabepixeln).
# Gemessen an von QGIS gerenderten Mustervierecken (Sonde baue_muster.py,
# Auswertung auswerte_muster.py): f_diagonal malt "\-Scharen, b_diagonal
# "/-Scharen, cross beide im rechten Winkel, je 1 px stark im 8-px-Raster;
# dense3/dense4 sind Dither-Raster mit 2 px Schritt (62 % bzw. 50 % Deckung),
# die MapServer-HATCH bei SIZE 2 zur Deckflaeche verschmelzen (gemessen) —
# naherungsweise die feinste linienhafte Stufe: SIZE 3 (76 %) bzw. SIZE 4
# (55 %) bei WIDTH 1. Der Abstand bleibt bei doppelter Kartengroesse gleich
# (gemessen), ist also Ausgabemasse: die STYLEs gehoeren in die PIXEL-Gruppe.
# MapServer dreht HATCH-ANGLE gegen den Uhrzeigersinn von horizontal (gemessen
# sonde_muster.py: 0 horizontal, 45 "/", 90 vertikal, 135 "\").
MUSTER_HATCH = {
    "f_diagonal": ((135, 8),),
    "b_diagonal": ((45, 8),),
    "cross": ((0, 8), (90, 8)),
    "dense3": ((135, 3),),
    "dense4": ((45, 4),),
    "horizontal": ((0, 8),),
    "vertical": ((90, 8),),
}

# data-defined fillStyle: case when "feld" is|= 'wert' then 'stil' [...] else
# 'stil' end. Gemessen (QGIS, Sonde baue_daten.py an Originalvorlagen): die
# Vergleichsformen `is 'true'`, `is true` und `= 'true'` treffen ausschliesslich
# die Zeichenkette 'true' — das Attribut 'True' aus dem GML trifft keinen davon,
# der else-Zweig malt. Nackte Booleans (`=true`, `=false`) treffen NIE (gemessen
# an 'True'/'False'/NULL/'true'); solche WHENs sind tot und entfallen. MapServer
# `eq` ist ebenfalls case-sensitiv (gemessen sonde_muster.py: ('[f]' eq 'true')
# laesst f='True' verfehlen) — die Uebersetzung ('[feld]' eq 'wert') verhaelt
# sich wie QGIS' `is`; das zitierte Feld ist Pflicht, unzitiertes [f] eq 'wert'
# ist an TEXT-Spalten ein yyparse-Fehler (Vermerk bei _ausdruck_typgerecht).
# Andere Operatoren als eq kennt der Ausdrucksaufbau nicht.
CASE_WHEN = re.compile(
    r'when\s+"([^"]+)"\s*(?:is|=)\s*(?:\'([^\']*)\'|(true|false))\s+then\s+'
    r"\'([^\']+)\'", re.I)
CASE_ELSE = re.compile(r"\belse\s+'([^']+)'\s*end\b", re.I)


def _datengetriebene_fuelle(ebene):
    """([(bedingung, feld, stilname)], sonst_stilname) aus dem data-defined
    fillStyle einer SimpleFill-Ebene, sonst None.

    Lebende WHENs sind die mit verglichenem Zeichenkettenwert; tote (nackte
    Booleans, gemessen: treffen nie) entfallen. None — und damit Rueckfall auf
    den statischen style — auch bei inaktivem Ausdruck, bei fehlendem else
    oder bei WHEN-Formen, die nicht als Feldvergleich lesbar sind (z. B.
    try("ebene") < 0 bei FP_Gewaesser; dort entscheidet der else-Wert, weil
    try() an der Zeichenkette scheitert — gemessen immer solid)."""
    for option in ebene.iter("Option"):
        if option.get("name") != "fillStyle":
            continue
        aktiv, ausdruck = False, None
        for unter in option.iter("Option"):
            if unter.get("name") == "active":
                aktiv = (unter.get("value") or "").strip().lower() == "true"
            elif unter.get("name") == "expression":
                ausdruck = unter.get("value")
        if not aktiv or not ausdruck:
            return None
        text = " ".join(ausdruck.split())
        if not text.lower().lstrip().startswith("case"):
            return None
        funde = CASE_WHEN.findall(text)
        if not funde:
            if re.search(r"\bwhen\b", text, re.I):
                return None          # WHEN unlesbar: nichts behaupten
        # zitiertes Feld im Vergleich: an TEXT-Spalten ist [f] eq 'wert' ein
        # yyparse-Fehler, nur ('[f]' eq 'wert') trifft (gemessen, Vermerk bei
        # _ausdruck_typgerecht — derselben Form folgt TEXT_VERGLEICH)
        zweige = [("('[%s]' eq '%s')" % (feld, wert), feld, stil.lower())
                  for feld, wert, nackig, stil in funde if not nackig]
        sonst = CASE_ELSE.search(text)
        if sonst is None:
            return None
        return zweige, sonst.group(1).lower()
    return None


def _fuell_stile(stilname, fuelle, rand_zeilen, einheit, bericht):
    """[(einheit, STYLE-Text)] einer SimpleFill-Fuellung nach Stilnamen.

    'no' (QGIS' kein Brush) laesst nur den Rand uebrig, Musterstile werden zu
    HATCH-STYLEs in der PIXEL-Gruppe, alles andere — solid und unbekannte
    Muster — zur Vollflaeche. Randzeilen koennen mitgegeben werden (statischer
    Stil: eine STYLE-Zeile wie bisher) oder leer bleiben (Zweigaufteilung:
    der Rand wandert als gemeinsame STYLE an alle CLASSen)."""
    ergebnis = []
    if stilname == "no":
        if rand_zeilen:
            ergebnis.append((einheit, "    STYLE\n%s\n    END"
                             % "\n".join(rand_zeilen)))
        return ergebnis
    if stilname in MUSTER_HATCH:
        if fuelle is None:
            return ergebnis
        for winkel, groesse in MUSTER_HATCH[stilname]:
            zeilen = ["      COLOR %s" % _farbe_text(fuelle),
                      '      SYMBOL "%s"' % SCHRAFFUR_SYMBOL,
                      "      SIZE %.3f" % groesse,
                      "      WIDTH 1.000",
                      "      ANGLE %.4g" % winkel]
            ergebnis.append(("PIXEL", "    STYLE\n%s\n    END"
                             % "\n".join(zeilen)))
        if rand_zeilen:
            ergebnis.append((einheit, "    STYLE\n%s\n    END"
                             % "\n".join(rand_zeilen)))
        bericht["Muster uebersetzt: %s" % stilname] += 1
        return ergebnis
    zeilen = []
    if fuelle is not None:
        zeilen.append("      COLOR %s" % _farbe_text(fuelle))
    zeilen.extend(rand_zeilen)
    if zeilen:
        ergebnis.append((einheit, "    STYLE\n%s\n    END" % "\n".join(zeilen)))
    return ergebnis


def symbol_uebersetzen(symbol, geometrie, svg_sammlung, bericht):
    """([(einheit, STYLE-Text, zweig)], aufteilung) eines QGIS-Symbols.

    Die Einheit wandert mit, weil MapServer SIZEUNITS je STYLE nicht kennt und
    die Regeln einer Objektart spaeter nach Einheiten getrennt werden.

    Der dritte Tuplewert ist die Zweignummer eines data-defined fillStyle:
    0 fuer alle CLASSen gemeinsam, 1..n fuer den n-ten WHEN-Zweig, -1 fuer
    den else-Zweig; ohne datengetriebene Fuellung durchgaengig 0. Die
    Aufteilung ist dann die Liste (bedingung, feld, stilname) der WHENs oder
    None — klassen_texte baut daraus die CLASSen mit EXPRESSION."""
    stile = []
    aufteilung = None
    schraffurt = set()
    if symbol is not None:
        # Zaehlbar festhalten, was verloren geht: eine Schraffur, die still
        # verschwindet, ist von einer falschen Zeichenvorschrift nicht zu
        # unterscheiden.
        notfall = None
        for ebene in symbol.iter("layer"):
            notfall = notfall or _qgis_farbe(_option(ebene, "color"))
        for ebene in symbol.findall("layer"):
            klasse = ebene.get("class")
            if klasse not in NICHT_NACHBILDBAR or ebene.get("enabled") == "0":
                continue
            if (klasse == "LinePatternFill" and geometrie == "POLYGON"
                    and _schraffur_baubar(ebene, notfall)):
                continue                      # wird Schraffur — kein Verlust
            bericht["Muster, das MapServer nicht baut: %s" % klasse] += 1
    for klasse, ebene, notfall_farbe, container in ebenen_des_symbols(symbol):
        if (container is not None
                and container.get("class") == "LinePatternFill"
                and geometrie == "POLYGON"):
            if id(container) in schraffurt:
                continue        # uebrige Innen-Ebenen des Containers: die
                                # Linien zeichnet jetzt das HATCH-Symbol, ein
                                # zuschaetzlicher Rand waere eine Erfindung
            # Der Container wird als Ganzes zu einem Schraffur-STYLE statt die
            # Linien einzeln: der verschachtelte SimpleLine gibt Linienfarbe
            # und -staerke, der Container Abstand (distance) und Richtung
            # (angle). Auf die maszeinheitlose PIXEL-Ebene, weil MapServer
            # TYPE HATCH nachweislich nur dort zeichnet (Vermerk bei
            # PIXEL_AUF_MM); als zweite STYLE-Zeile ueber der Fuellung, deren
            # Grundflaeche laut Sonde durchscheint.
            farbe = _schraffur_farbe(container, notfall_farbe)
            abstand = _zahl(container, "distance", 0)
            if (_option(container, "distance_unit") or "MM") == "MM" \
                    and farbe is not None \
                    and abstand * PIXEL_AUF_MM >= MIN_ABSTAND_PX:
                schraffurt.add(id(container))
                breite = 0.26                 # QGIS-Standardfeder (gemessen
                for unter in container.iter("layer"):      # 279 von 283 Regeln)
                    if (unter is not container
                            and unter.get("enabled") != "0"
                            and unter.get("class") == "SimpleLine"):
                        breite = _zahl(unter, "line_width", 0.26) or 0.26
                        break
                zeilen = ["      COLOR %s" % _farbe_text(farbe),
                          '      SYMBOL "%s"' % SCHRAFFUR_SYMBOL,
                          "      SIZE %.3f" % (abstand * PIXEL_AUF_MM),
                          "      WIDTH %.3f" % (breite * PIXEL_AUF_MM),
                          "      ANGLE %.4g" % _zahl(container, "angle", 0)]
                stile.append(("PIXEL",
                              "    STYLE\n%s\n    END" % "\n".join(zeilen), 0))
                bericht["Schraffur uebernommen"] += 1
                continue
        # Die Einheit der Groesse kommt aus der Ebene selbst; der Abstand einer
        # MarkerLine traegt seine eigene Einheit (interval_unit) und wird unten
        # separat umgerechnet.
        einheit = _einheit(ebene, klasse)
        if klasse == "SimpleFill" and geometrie == "POLYGON":
            # Die Randfarbe ertraegt keinen Alphakanal: gemessen ignoriert
            # der Renderer die Hex-Alpha-Form bei OUTLINECOLOR und malt
            # deckend (Rand ueber Gelb: (255,0,0) statt gemischt) — die
            # drei Komponenten sind ehrlicher als ein wirkungsloses a.
            rand = _qgis_farbe(_option(ebene, "outline_color"))
            rand_zeilen = []
            if rand:
                rand_zeilen.append("      OUTLINECOLOR %s"
                                   % " ".join(str(x) for x in rand[:3]))
                breite = _zahl(ebene, "outline_width", 0)
                if breite:
                    rand_zeilen.append("      WIDTH %s"
                                       % _groesse(breite, einheit))
            # Alpha 0 ist eine Aussage der Vorlage ("diese Flaeche bleibt
            # ungefuellt"), eine fehlende Option ist keine — die erbt die Farbe
            # des Containers. Beides gleichzubehandeln, machte aus der einen
            # durchsichtigen Flaeche des Bestands (FP_PrivilegiertesVorhaben,
            # Fuellung 255,0,112,0) eine deckend weisse.
            if _durchsichtig(ebene, "color"):
                if rand_zeilen:
                    stile.append((einheit, "    STYLE\n%s\n    END"
                                  % "\n".join(rand_zeilen), 0))
                continue
            zweig = _datengetriebene_fuelle(ebene)
            if zweig is not None and zweig[0]:
                # data-defined fillStyle: die Regel wird gesplittet — je
                # lebendem WHEN eine CLASS mit EXPRESSION, der else-Zweig als
                # reglose Fangklasse (klassen_texte). Der Rand ist allen
                # Zweigen gemeinsam: QGIS malt die Kontur auch beim Brush 'no'
                # (gemessen: BP_GenerischesObjekt zeigt bei 'no' nur den Rand).
                if aufteilung is None:
                    aufteilung = zweig[0]
                    bericht["datengetriebene Fuellung gesplittet"] += 1
                else:
                    bericht["zweite datengetriebene Fuellung im Symbol"] += 1
                fuelle = (_qgis_farbe(_option(ebene, "color"))
                          or notfall_farbe)
                if rand_zeilen:
                    stile.append((einheit, "    STYLE\n%s\n    END"
                                  % "\n".join(rand_zeilen), 0))
                for nr, (bedingung, feld, stil) in enumerate(zweig[0],
                                                             start=1):
                    for e, text in _fuell_stile(stil, fuelle, [], einheit,
                                                bericht):
                        stile.append((e, text, nr))
                for e, text in _fuell_stile(zweig[1], fuelle, [], einheit,
                                            bericht):
                    stile.append((e, text, -1))
                continue
            if zweig is not None:
                # kein lebender WHEN (z. B. nur die nackten, gemessen nie
                # treffenden Booleans bei FP_KeineZentr...): der else-Zweig
                # entscheidet allein — dort 'no', die Flaeche bleibt randlos
                # unbemaelt statt bisher voll ausgemalt.
                stilname = zweig[1]
            else:
                stilname = (_option(ebene, "style") or "solid").strip().lower()
            fuelle = None if stilname == "no" else (
                _qgis_farbe(_option(ebene, "color")) or notfall_farbe)
            stile.extend((e, text, 0) for e, text in _fuell_stile(
                stilname, fuelle, rand_zeilen, einheit, bericht))
        elif klasse == "SimpleLine":
            # Die QML fuehrt die Linienfarbe als `line_color` (gemessen 735-mal,
            # ein `color`-Option gibt es bei SimpleLine nicht) und das Muster als
            # `customdash`. Wer `color` und `custom_dash_pattern` liest — die
            # Namen der SimpleFill-Ebene — laesst 133 Linienregeln leer laufen
            # und zeichnet solide Linien gestrichelt.
            stil = (_option(ebene, "line_style") or "solid").strip().lower()
            if stil in ("none", "no"):
                continue
            farbe = (_qgis_farbe(_option(ebene, "line_color")
                                 or _option(ebene, "color")) or notfall_farbe)
            if farbe is None:
                continue
            zeilen = []
            breite = _zahl(ebene, "line_width", 0) or _zahl(ebene, "stroke_width", 0)
            if geometrie == "POLYGON":
                # Eine Linie auf einer Polygon-Ebene ist der Rand. Die Fuellung
                # bleibt weg — gemessen an einem Viereck ueber blauem
                # Untergrund: ein STYLE ohne COLOR laesst den Untergrund durch
                # (8931 von 9801 px blau) und zeichnet den Rand genauso
                # (412 px gegenueber 414 px bei weisser Fuellung), waehrend
                # COLOR 255 255 255 1326 px deckend uebermalt und damit alles
                # Darunterliegende loescht. Kein Schwarz-Rueckfall: den gibt es
                # nur bei ausdruecklichem COLOR 0 0 0 (1711 px schwarz).
                zeilen.append("      OUTLINECOLOR %s"
                              % " ".join(str(x) for x in farbe[:3]))
            else:
                zeilen.append("      COLOR %s" % _farbe_text(farbe))
            if breite:
                zeilen.append("      WIDTH %s" % _groesse(breite, einheit))
            muster = _option(ebene, "customdash") if stil != "solid" else None
            if muster and muster.strip() in ("", "0"):
                muster = None
            if muster is None and stil != "solid":
                # QGIS nennt das Muster nur, wenn jemand es angefasst hat; die
                # Strichart allein bestimmt die Folge (Werte in Millimetern,
                # wie die Linienbreite derselben Ebene).
                muster = STRICHARTER.get(stil)
            if muster:
                try:
                    werte = [float(x) for x in re.split(r"[;,\s]+", muster.strip()) if x]
                    if len(werte) >= 2 and all(w > 0 for w in werte):
                        zeilen.append("      PATTERN %s END"
                                      % " ".join(_groesse(w, einheit) for w in werte))
                except ValueError:
                    pass
            stile.append((einheit, "    STYLE\n%s\n    END" % "\n".join(zeilen), 0))
        elif klasse in ("SimpleMarker", "SvgMarker"):
            kennung = None
            if klasse == "SvgMarker":
                kennung = _svg_auspacken(ebene, svg_sammlung)
                if kennung is None:
                    # Die QML verweist auf eine externe SVG-Datei, die im Plugin
                    # neben der QML liegt — ohne sie bleibt nichts zu zeichnen.
                    bericht["Planzeichen-Datei fehlt"] += 1
                    continue
                symbol_name = "svg_qml_%s" % kennung
            else:
                symbol_name = MARKER_FORM.get((_option(ebene, "name") or "").lower())
                if symbol_name is None:
                    continue
            farbe = _qgis_farbe(_option(ebene, "color")) or notfall_farbe
            zeilen = ["      SYMBOL \"%s\"" % symbol_name]
            if farbe:
                zeilen.append("      COLOR %s" % _farbe_text(farbe))
            rand = _qgis_farbe(_option(ebene, "outline_color"))
            if rand:
                zeilen.append("      OUTLINECOLOR %s"
                              % " ".join(str(x) for x in rand[:3]))
            groesse = _zahl(ebene, "size", 0)
            if groesse:
                zeilen.append("      SIZE %s" % _groesse(groesse, einheit))
            # MarkerLine: Zeichen im Abstand entlang der Linie. Ohne GAP setzt
            # MapServer an jeden Eckpunkt (gemessen 9 320 Pixel), mit GAP 40
            # stehen sie vereinzelt (2 812) — erst das ist die QGIS-Vorstellung.
            if container is not None and container.get("class") == "MarkerLine":
                abstand = _zahl(container, "interval", 0)
                if abstand:
                    zeilen.append("      GAP %s"
                                  % _groesse(abstand, _einheit(container, "MarkerLine")))
                if (_option(container, "rotate") or "0") not in ("0", "false"):
                    zeilen.append("      ANGLE AUTO")
            stile.append((einheit, "    STYLE\n%s\n    END" % "\n".join(zeilen), 0))
        elif klasse in CONTAINER:
            bericht["Muster nicht nachbildbar: %s" % klasse] += 1
    return stile, aufteilung


def _groesse(wert, einheit):
    """Zahl in der Einheit der Ebene: Millimeter werden zu Zoll geteilt,
    Kartenmasse bleiben stehen (MapServer rechnet sie ueber die Karteneinheit)."""
    return "%.3f" % (wert / MM_AUF_ZOLL) if einheit == "MM" else "%.3f" % wert


def grunddarstellung(geometrie):
    """Zeichenbare Grundregel, wenn es fuer die Objektart kein QML gibt.

    Bewusst eigenmaechtig gestaltet — niemand hat diese Darstellung gepflegt.
    Sie verhindert nur, dass eine Objektart im Stil qml ganz fehlt."""
    if geometrie == "POLYGON":
        return ('    STYLE\n      COLOR 229 229 229\n'
                '      OUTLINECOLOR 90 90 90\n      WIDTH 0.300\n    END')
    if geometrie == "LINESTRING":
        return '    STYLE\n      COLOR 90 90 90\n      WIDTH 0.400\n    END'
    return ('    STYLE\n      SYMBOL "xplan_circle"\n'
            '      COLOR 90 90 90\n      SIZE 0.150\n    END')


def klassen_texte(geometrie, regeln, symbole, svg_sammlung):
    """{einheit: [CLASS-Texte]} fuer eine Objektart, plus Bericht.

    Eine Regel ohne Filter wird zuletzt eingestellt: MapServer zeichnet pro
    Feature nur die ERSTE passende CLASS (gemessen MapServer 8.4, Sonde
    sonde_stapel.py: CLASSen [alle, privat] lassen das Feature mit
    nutzungsform=1000 gelb — die reglose CLASS greift zuerst; vertauscht
    blue). Damit entspricht die erste passende CLASS der obersten
    zeichnenden QGIS-Regel: die reglose Regel liegt als letzte unten und
    faengt die Features, die keine der spezifischen Regeln treffen —
    dasselbe Bild wie in QGIS, wo sie als unterste zuerst gezeichnet und
    von den spezifischen Regeln uebermalt wird. Frueher wurde sie
    verworfen; damit fehlte z. B. bei BP_StrassenVerkehrsFlaeche die gelbe
    "alle"-Flaeche fuer alle Strassen ohne nutzungsform=1000.

    Sind am Ende alle Regeln entfallen (unparbarer Ausdruck, kein zeichenbares
    Symbol), bleibt die Grunddarstellung — die Objektart fehlt dann nicht ganz,
    zeichnet aber in einer bewusst eigenmaechtigen Darstellung.

    Die Liste der Regeln wird umgekehrt abgearbeitet. QGIS zeichnet alle
    treffenden Regeln in Listenreihenfolge und uebermalt sie — sichtbar ist
    die ZULETZT getroffene (oberste) Regel; MapServer nimmt pro Feature die
    ERSTE passende CLASS (gemessen, s. o.). Umgekehrte LISTENREIHENFOLGE
    macht aus der obersten QGIS-Regel die erste passende CLASS. Fuer disjunkte
    Regeln (der Katalog-Scan zehlt nur 25 Ueberlappungspaare in 7 von 176
    Objektarten) ist die Umkehr wirkungslos; ohne sie gewannen ueberlappende
    Regeln in QML-Reihenfolge — gemessen an BP_AnpflanzungBindungErhaltung:
    „davon Bindung Erhaltung" (([massnahme] eq 1000)) verdeckte die QGIS-oberste
    „Gegenstand nicht definiert" ('[gegenstand]' eq '') fuer Merkmale mit
    beidem (Katalog-Scan ueber alle Klassendateien). Die Fangregeln (ohne
    Filter) bleiben davon unberuehrt: sie stehen in jeder QML als erste und
    landen durch die Umkehr wie durch die Faenger-Tonne zuletzt."""
    bericht = collections.Counter()
    nach_einheit = {"MM": [], "KARTE": [], "PIXEL": []}
    fangstoesse = {"MM": [], "KARTE": [], "PIXEL": []}
    for filter_roh, symbolname, label in reversed(regeln):
        ausdruck, felder = (ausdruck_uebersetzen(filter_roh)
                            if (filter_roh or "").strip() else (None, ()))
        if (filter_roh or "").strip() and ausdruck is None:
            bericht["Ausdruck nicht uebernehmbar"] += 1
            continue
        stile, aufteilung = symbol_uebersetzen(symbole.get(symbolname),
                                               geometrie, svg_sammlung,
                                               bericht)
        if not stile:
            bericht["Symbol nicht zeichenbar"] += 1
            continue
        if aufteilung:
            # data-defined fillStyle: je WHEN eine CLASS und eine else-Klasse,
            # die die WHEN-Merkmale mit NOT ausschliesst. Die Negation ist
            # kein Schmuck: der Helfer baut je Maszeinheit einen eigenen
            # LAYER, und die Schraffur-Ebene (FALSE) zeichnet unabhaengig von
            # der Fuellungs-Ebene ueber ihr — eine reglose else-Klasse
            # malte das Muster auch ueber die halbdeckende solid-Fuellung
            # der dann-Merkmale (gemessen sonde_klassenstapel_muster.py:
            # pro FEATURE und EBENE traegt shape.classindex nur die erste
            # passende CLASS, Ebenen stapeln sich aber unabhaengig).
            # Die WHEN-Zweige schliessen einander aus (derselbe
            # Feldvergleich, verschiedene Werte), ihre Reihenfolge ist
            # gleichgueltig. Regeln ohne Filter wandern mit ihren
            # Zweigklassen in den Faenger-Eimer — nach den spezifischen
            # Regeln, was die QGIS-Grundregel unten nachbildet; die
            # Ausdruecke halten die Zweige auseinander (dann vor else).
            negation = " OR ".join(b for b, f, s in aufteilung)
            klassen = []
            for nr, (bedingung, feld, stil) in enumerate(aufteilung, start=1):
                eigene_stile = [(e, t) for e, t, z in stile if z in (0, nr)]
                if not eigene_stile:
                    continue
                # der ganze Ausdruck braucht EIN eigenes Klammerpaar: MapServer
                # zieht vor dem Parsen das erste `(` und das letzte `)` ab
                # (gemessen sonde_klammer.py — `(([f]=1)) AND ('[g]' eq 'x')`
                # beginnt und endet mit einer Klammer, verliert so ihr
                # Gleichgewicht und entlaesst die Anfrage mit yyparse-Fehler;
                # dasselbe in EIN Paar gefasst parst und zeichnet). Die
                # bedingung bringt ihre eigenen Klammern mit, die um den
                # ganzen Ausdruck sind nicht doppelt.
                klassen.append((("(%s AND %s)" % (ausdruck, bedingung))
                                if ausdruck else bedingung,
                                tuple(felder) + (feld,), eigene_stile,
                                ausdruck is None))
            sonst_stile = [(e, t) for e, t, z in stile if z in (0, -1)]
            if sonst_stile:
                sonst_ausdruck = ("(%s AND NOT (%s))" % (ausdruck, negation)
                                  if ausdruck else "NOT (%s)" % negation)
                klassen.append((sonst_ausdruck,
                                tuple(felder) + tuple(f for b, f, s
                                                      in aufteilung),
                                sonst_stile, ausdruck is None))
        else:
            klassen = [(ausdruck, felder, [(e, t) for e, t, z in stile],
                        ausdruck is None)]
        # Nach Einheiten trennen: SIZEUNITS gilt je Ebene, nicht je STYLE.
        for klassenausdruck, klassenfelder, eigene_stile, fang in klassen:
            for einheit in ("MM", "KARTE", "PIXEL"):
                eigene = [text for einheit_stil, text in eigene_stile
                          if einheit_stil == einheit]
                if not eigene:
                    continue
                kopf = '  CLASS\n    NAME "%s"\n' % (
                    (label or "Regel").replace('"', "'")[:60])
                if klassenausdruck:
                    kopf += '    EXPRESSION %s\n' % klassenausdruck
                kopf += '    METADATA\n'
                kopf += '      "qml_geometrie" "%s"\n' % GEOMETRIE_BUCHSTABE[geometrie]
                kopf += '      "qml_felder" "%s"\n' % ",".join(klassenfelder)
                kopf += '      "qml_sizeunits" "%s"\n' % (
                    {"MM": "INCHES", "KARTE": "METERS", "PIXEL": "FALSE"}[einheit])
                kopf += '    END\n'
                ziel = (fangstoesse if fang else nach_einheit)[einheit]
                ziel.append(kopf + "\n".join(eigene) + "\n  END")
        if ausdruck is None:
            bericht["uebernommen (Regel ohne Filter, letzte Klasse)"] += 1
        else:
            bericht["uebernommen"] += 1
    for einheit in nach_einheit:
        # Die fanglose CLASS zuletzt: als erste wuerde sie alles treffen und
        # die spezifischen Regeln verdecken (derselbe Waechter wie in der
        # Suite: test_jede_klasse_traegt_geometrie_und_maszeinheit).
        nach_einheit[einheit].extend(fangstoesse[einheit])
    if not any(nach_einheit.values()):
        # Der Vermerkblock ist kein Schmuck: ohne qml_geometrie gilt die Klasse
        # bei der Vorauswahl fuer JEDE Geometrie (meta.get(..., "A")) und landet
        # als Catch-all vor den echten Regeln fremder Ebenen — gemessen an
        # FP_Gruen: zwei Grunddarstellungen ohne Vermerk vor den fuenf
        # Punktregeln, die damit nie gezeichnet wurden.
        grund = ('  CLASS\n    NAME "Grunddarstellung"\n'
                 '    METADATA\n'
                 '      "qml_geometrie" "%s"\n'
                 '      "qml_felder" ""\n'
                 '      "qml_sizeunits" "INCHES"\n'
                 '    END\n'
                 '%s\n  END'
                 % (GEOMETRIE_BUCHSTABE[geometrie], grunddarstellung(geometrie)))
        nach_einheit["MM"] = [grund]
        bericht["Grunddarstellung"] += 1
    return nach_einheit, bericht


# --------------------------------------------------------------- Erzeugung ----

VORKOPF = """# Erzeugt von mapserver/qml_klassen/qml_nach_mapfile.py — nicht von Hand
# aendern. Vorlage: xplan-reader 0.37.0 (GPL v3, kreis-viersen/xplan-reader).
{vorlagen}
# Herkunftsvermerk statt Lizenztext, wie bei den SE-Vorlagen der XPlanBox im
# Stil "mapfile" ueblich; die Lizenz des Vorlagenwerks pflegt das Repo.
"""

VORKOPF_GRUND = """# Erzeugt von mapserver/qml_klassen/qml_nach_mapfile.py — nicht von Hand
# aendern. Grunddarstellung fuer Objektarten, fuer die der xplan-reader keine
# QML fuehrt: eigener Entwurf, aus keiner Vorlage abgeleitet — deshalb hier
# ohne Herkunftsvermerk auf das GPL-v3-Werk, dem die uebrigen Dateien dieses
# Ordners entstammen.
"""


def vorlagen_vermerk(dateinamen):
    """Die QML-Dateien, die zu dieser CLASS-Datei beigetragen haben.

    Es koennen drei sein — je Geometrieform eine (``..._Flaeche.qml``,
    ``..._Linie.qml``, ``..._Punkt.qml``). Nur eine davon zu nennen, wäre ein
    Herkunftsvermerk, der an der falschen Stelle sucht.
    """
    if not dateinamen:
        return "# Vorlagen: unbekannt"
    return textwrap.fill("Vorlagen: " + ", ".join(dateinamen), width=79,
                         initial_indent="# ", subsequent_indent="#   ")


def erzeuge(qml_ordner, ausgabe=KLASSEN_DIR):
    """Schreibt CLASS-Dateien, SVG-Planzeichen und SYMBOLSET; liefert Bericht."""
    svg_sammlung = {}
    bericht = collections.Counter()
    objektarten = collections.defaultdict(dict)      # objektart -> einheit -> texte
    herkunft = collections.defaultdict(list)   # objektart -> QML-Dateien
    for dateiname in sorted(os.listdir(qml_ordner)):
        if not dateiname.endswith(".qml"):
            continue
        try:
            gelesen = qml_lesen(os.path.join(qml_ordner, dateiname))
        except ET.ParseError:
            bericht["QML unlesbar"] += 1
            continue
        if gelesen is None:
            bericht["Dateiname ohne Geometrie-Anhang"] += 1
            continue
        objektart, geometrie, regeln, symbole, _beschriftung = gelesen
        texte, eigener_bericht = klassen_texte(geometrie, regeln, symbole, svg_sammlung)
        bericht.update(eigener_bericht)
        for einheit, klassen in texte.items():
            if klassen:
                objektarten[objektart].setdefault(einheit, []).extend(klassen)
                if dateiname not in herkunft[objektart]:
                    herkunft[objektart].append(dateiname)
    if not objektarten:
        raise SystemExit("keine einzige Objektart uebersetzt — QML-Ordner pruefen: %s"
                         % qml_ordner)

    if not os.path.isdir(ausgabe):
        os.makedirs(ausgabe)
    for objektart, gruppen in sorted(objektarten.items()):
        zeilen = [VORKOPF.format(vorlagen=vorlagen_vermerk(herkunft[objektart]))]
        for einheit in ("MM", "KARTE", "PIXEL"):
            zeilen.extend(gruppen.get(einheit, []))
        with open(os.path.join(ausgabe, "%s.map" % objektart), "w",
                  encoding="utf-8") as datei:
            datei.write("\n".join(zeilen) + "\n")
    bericht["Objektarten"] = len(objektarten)

    # Grunddarstellung als eigene Datei: Objektarten, fuer die der xplan-reader
    # keine QML fuehrt, sollen im Stil qml nicht fehlen. Der Text liegt hier und
    # nicht im Helper, damit es genau eine Quelle dieser Darstellung gibt.
    grund = []
    for geometrie, buchstabe in (("POLYGON", "S"), ("LINESTRING", "L"), ("POINT", "P")):
        grund.append('  CLASS\n    NAME "Grunddarstellung %s"\n'
                     '    METADATA\n'
                     '      "qml_geometrie" "%s"\n'
                     '      "qml_felder" ""\n'
                     '      "qml_sizeunits" "INCHES"\n'
                     '    END\n'
                     '%s\n  END' % (buchstabe, buchstabe, grunddarstellung(geometrie)))
    with open(os.path.join(ausgabe, "%s.map" % GRUND_DATEI), "w",
              encoding="utf-8") as datei:
        datei.write(VORKOPF_GRUND + "\n" + "\n".join(grund) + "\n")

    # Planzeichen und SYMBOLSET gehoeren zum Ausgabeverzeichnis — nicht zum
    # Verzeichnis dieses Skripts. Ein Probelauf in einen Testordner schrieb
    # sonst die SYMBOLSET des Repos stillschweigend um (gemessen: class-Dateien
    # im Probenordner, symbole_qml.sym im Repo).
    symbol_dir = os.path.join(ausgabe, "symbole")
    symbolset_datei = os.path.join(ausgabe, "symbole_qml.sym")
    os.makedirs(symbol_dir, exist_ok=True)
    for dateiname, text in sorted(svg_sammlung.items()):
        with open(os.path.join(symbol_dir, dateiname), "w", encoding="utf-8") as datei:
            datei.write(text)
    zeilen = ["SYMBOLSET",
              "# Erzeugt von qml_nach_mapfile.py — nicht von Hand aendern.",
              "# Die svg_qml_*-Planzeichen stammen aus den RuleRenderern der",
              "# QMLs des xplan-reader 0.37.0 (GPL v3, kreis-viersen/xplan-reader)",
              "# und liegen als SVG-Dateien unter symbole/. Die vier einfachen",
              "# Vektorschriften (xplan_circle, xplan_square, xplan_triangle,",
              "# xplan_line) sind eigener Entwurf — sie stehen fuer die",
              "# QGIS-Marker ohne Vorlagebild. Die IMAGE-Pfade gelten relativ zu",
              "# DIESER Datei.",
              "  SYMBOL", '    NAME "xplan_circle"', "    TYPE ELLIPSE",
              "    FILLED TRUE", "    POINTS", "      1 1", "    END", "  END",
              "  SYMBOL", '    NAME "xplan_square"', "    TYPE VECTOR",
              "    FILLED TRUE", "    POINTS", "      0 0", "      1 0",
              "      1 1", "      0 1", "    END", "  END",
              "  SYMBOL", '    NAME "xplan_triangle"', "    TYPE VECTOR",
              "    FILLED TRUE", "    POINTS", "      0.5 0", "      1 1",
              "      0 1", "    END", "  END",
              "  SYMBOL", '    NAME "xplan_hexagon"', "    TYPE VECTOR",
              "    FILLED TRUE", "    POINTS", "      0.25 0", "      0.75 0",
              "      1 0.5", "      0.75 1", "      0.25 1", "      0 0.5",
              "    END", "  END",
              "  SYMBOL", '    NAME "xplan_octagon"', "    TYPE VECTOR",
              "    FILLED TRUE", "    POINTS", "      0.3 0", "      0.7 0",
              "      1 0.3", "      1 0.7", "      0.7 1", "      0.3 1",
              "      0 0.7", "      0 0.3", "    END", "  END",
              "  SYMBOL", '    NAME "xplan_line"', "    TYPE VECTOR",
              "    FILLED FALSE", "    POINTS", "      0 0.5", "      1 0.5",
              "    END", "  END"]
    if any(SCHRAFFUR_SYMBOL in text
           for gruppen in objektarten.values()
           for klassen in gruppen.values()
           for text in klassen):
        # Eine HATCH-Einheitszelle fuer alle Schraffuren: Abstand, Staerke
        # und Richtung tragen die STYLEs der CLASS-Dateien. Die Punkte muessen
        # einen geschlossenen Umriss bilden — mit offenem Zweit-Punktesegment
        # zeichnet MapServer nichts (gemessen, Sonde sonde_groesse.py).
        zeilen += ['  SYMBOL', '    NAME "%s"' % SCHRAFFUR_SYMBOL,
                   "    TYPE HATCH", "    POINTS",
                   "      0 0", "      1 0", "      1 1", "      0 1",
                   "      0 0", "    END", "  END"]
    for dateiname in sorted(svg_sammlung):
        kennung = dateiname[len("qml_"):-len(".svg")]
        zeilen.append('  SYMBOL\n    NAME "svg_qml_%s"\n    TYPE SVG\n'
                      '    IMAGE "symbole/%s"\n  END' % (kennung, dateiname))
    zeilen.append("END")
    with open(symbolset_datei, "w", encoding="utf-8") as datei:
        datei.write("\n".join(zeilen) + "\n")
    bericht["Planzeichen (SVG)"] = len(svg_sammlung)
    return bericht


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Aufruf: qml_nach_mapfile.py <styles-ordner mit .qml> "
                         "[ausgabe-ordner]")
    bericht = erzeuge(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else KLASSEN_DIR)
    for grund, anzahl in sorted(bericht.items(), key=lambda kv: -kv[1]):
        print("%-42s %5d" % (grund, anzahl))


if __name__ == "__main__":
    main()
