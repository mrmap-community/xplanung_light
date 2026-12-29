# -*- coding: utf-8 -*-
"""Helfer fuer den vollvektoriellen Plan-OWS.

Quelle ist das am Plan gespeicherte XPlanung-GML (`XPlan.xplan_gml`),
aufgefrischt um die aktuellen Datenbank-Attribute — exakt das Dokument, das
auch die Proxy-Route `/bplan/<pk>/xplan/` ausliefert. Damit gilt fuer den
Vektordienst dieselbe Objektberechtigung wie fuer den Plan selbst (public),
und Attributaenderungen des Verwalters sind sofort gezeichnet. Auf
Wirksamkeit wird nicht geprueft (Entscheidung 21.12.2026): Plaene sind als
Vektordienst auch vor dem Inkrafttretensdatum verfuegbar.
Ein Plan gilt als vollvektoriell, wenn sein GML per GDAL Objektarten mit
Geometrie und Features enthaelt, fuer die das mitgelieferte SLD eine
Zeichenvorschrift hat (NamedLayer). Was nicht gerendert werden kann,
erscheint nicht als Layer — der Dienst publiziert nur, was er zeichnet.
"""
import hashlib
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from django.conf import settings
from django.contrib.gis.gdal import DataSource
from django.contrib.gis.geos import Point
from django.contrib.gis.gdal.prototypes import ds as ds_capi, geom as geom_capi
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Geometrietyp-Namen aus GDAL auf MapServer-TYPE abgebildet
TYP_KARTE = {"Polygon": "POLYGON", "LineString": "LINE", "Point": "POINT"}

# MapServer-TYPE auf ogr2ogr -nlt durchgereicht (Nachkonvertierung, s. u.)
TYP_OGR2OGR = {"POLYGON": "POLYGON", "LINE": "LINESTRING", "POINT": "POINT"}

SLD_PFAD = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/sld/xplanung.sld"))
# MapServer loest die relativen xlink:href der ExternalGraphic im SLD
# ("symbols/x.svg") gegen den Pfad auf, der msLoadMapFromString als
# mappath uebergeben wird — nicht gegen den SLD-Pfad. Die Symbole liegen
# neben dem SLD, also muss dorthin gezeigt werden (gemessen MapServer
# 8.4: mit BASE_DIR als mappath scheiterte der komplette Layer an
# "unable to open file <BASE_DIR>/symbols/bauverbotszone.png").
KARTE_PFADE = os.path.dirname(SLD_PFAD) + os.sep
FONTS_LIST = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/fonts/fonts.list"))
TEMPLAT_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/mapfile_templates"))
# CLASS-Dateien aus den SE-Vorlagen der XPlanBox (Stil "mapfile"): je
# Objektart eine Datei, erzeugt von mapserver/sld/se_nach_mapfile.py
SE_KLASSEN_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/se_klassen"))
# SYMBOLSET fuer die Planzeichen des "mapfile"-Stils. Der Konverter schreibt
# es in denselben Ausgabeordner wie die CLASS-Dateien, deshalb liegt es dort
# und nicht neben den Symbolen: MapServer loest die IMAGE-Pfade der Datei
# gegen den mappath auf (KARTE_PFADE = mapserver/sld/), nicht gegen den Ort
# der .sym — gemessen MapServer 8.4.
SYMBOLSET_PFAD = os.path.join(SE_KLASSEN_DIR, "symbole_xplan.sym")

# CLASS-Dateien des Stils "qml": erzeugt von
# mapserver/qml_klassen/qml_nach_mapfile.py aus den QGIS-QML-Zeichenvorschriften
# des xplan-reader. Wie beim "mapfile"-Stil liegen die Dateien im Repo, zur
# Laufzeit wird kein QML gelesen.
QML_KLASSEN_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/qml_klassen"))
# Traegt neben den SVG-Planzeichen die einfachen Vektorschriften (Kreis,
# Quadrat, Dreieck); IMAGE-Pfade gelten relativ zu dieser Datei.
QML_SYMBOLSET_PFAD = os.path.join(QML_KLASSEN_DIR, "symbole_qml.sym")
# Grunddarstellung fuer Objektarten, fuer die der xplan-reader keine QML fuehrt.
# Der Konverter schreibt sie als eigene Datei — eine zweite Quelle desselben
# Textes im Helper waere eine zweite Behauptung ueber die Darstellung.
QML_GRUND_DATEI = "_grund"

# SLD-Dateien des Stils "qmlsld": erzeugt von mapserver/qml_sld/qml2sld.py mit
# QGIS' eigenem SLD-Export aus denselben QML-Zeichenvorschriften des
# xplan-reader wie beim "qml"-Stil. Wie dort liegen die Dateien im Repo, zur
# Laufzeit wird kein QGIS gebraucht.
QML_SLD_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/qml_sld"))
# Kopien mit Laufzeitschutz (siehe qmlsld_fuer_mapfile), analog zum
# SLD-Ordner des "sld"-Stils unter MEDIA_ROOT
QML_SLD_VERZEICHNIS = "ows_qmlsldcache"
# QGIS fuehrt die SLD-Dateien nach dem Vorbild der QML-Namen
# "Objektart_Geometrie"; der Anhang entscheidet, welche Datei zu einer Ebene
# gehoert (dieselbe Objektart kann in einem Plan flaechig, in einem anderen
# linienhaft vorkommen — siehe _klasse_zur_ebene)
QML_SLD_ANHANG = {"POLYGON": "Flaeche", "LINE": "Linie", "POINT": "Punkt"}

SLD_NS = "{http://www.opengis.net/sld}"


def renderbare_objektarten(sld_pfad=SLD_PFAD):
    """Menge der Objektarten, fuer die das SLD eine Zeichenvorschrift hat.

    Geaendert wird nur bei Katalog-Updates; gecacht wird bis zur naechsten
    Aenderung der SLD-Datei (Schluessel aus Pfad und Aenderungszeit).
    """
    schluessel = "sld_objektarten_%s_%s" % (
        os.path.basename(sld_pfad), int(os.path.getmtime(sld_pfad)))
    objektarten = cache.get(schluessel)
    if objektarten is None:
        wurzel = ET.parse(sld_pfad).getroot()
        objektarten = set()
        for named_layer in wurzel.iter(SLD_NS + "NamedLayer"):
            name_el = named_layer.find(SLD_NS + "Name")
            if name_el is not None and (name_el.text or "").strip():
                objektarten.add(name_el.text.strip())
        cache.set(schluessel, objektarten, 3600)
    return objektarten


# Kopie des SLD ohne duplizierte NamedLayer-Namen (s. sld_fuer_mapfile)
SLD_VERZEICHNIS = "ows_sldcache"

# Objektarten mit Punktsymbol-Regeln, die in der XPlan-SLD nur als
# unsichtbare Platzhalterkreise angelegt sind (s. _sichtbar_machen)
PRAESENTATIONS_OBJEKTARTEN = {"XP_PPO", "XP_PTO", "XP_FPO", "XP_LPO"}
OGC_NS = "{http://www.opengis.net/ogc}"


def _beschriftungsregel(objektart):
    """Textregel fuer eine Ebene mit aufschrift-Attribut.

    Die SE-Vorlagen der XPlanBox fuehrten TextSymbolizer; se_nach_sld.py
    hat sie verworfen ("leere Etiketten", deegree zog den Text aus
    xplan:schriftinhalt) — ohne Ersatz gibt es im Plan-OWS keinerlei
    Beschriftung. Der Text kommt aus dem Attribut aufschrift, das nach
    XPlanung nicht nur die Praesentationsobjekte, sondern z. B. auch
    Flaechen fuehren; fehlt das Attribut in den Daten oder ist es leer,
    zeichnet MapServer nichts."""
    regel = ET.Element(SLD_NS + "Rule")
    name = ET.SubElement(regel, SLD_NS + "Name")
    name.text = "%s_beschriftung" % objektart.lower()
    text = ET.SubElement(regel, SLD_NS + "TextSymbolizer")
    label = ET.SubElement(text, SLD_NS + "Label")
    prop = ET.SubElement(label, OGC_NS + "PropertyName")
    prop.text = "aufschrift"
    font = ET.SubElement(text, SLD_NS + "Font")
    for art, wert in (("FontFamily", "arial"), ("FontStyle", "Normal"),
                      ("FontSize", "10")):
        element = ET.SubElement(font, SLD_NS + art)
        literal = ET.SubElement(element, OGC_NS + "Literal")
        literal.text = wert
    fuellung = ET.SubElement(text, SLD_NS + "Fill")
    css = ET.SubElement(fuellung, SLD_NS + "CssParameter")
    css.set("name", "fill")
    css.text = "#000000"
    halo = ET.SubElement(text, SLD_NS + "Halo")
    radius = ET.SubElement(halo, SLD_NS + "HaloRadius")
    radius.text = "1"
    halo_fuellung = ET.SubElement(halo, SLD_NS + "HaloFill")
    css_weiss = ET.SubElement(halo_fuellung, SLD_NS + "CssParameter")
    css_weiss.set("name", "fill")
    css_weiss.text = "#ffffff"
    return regel


def felder_aus_quelle(quell_pfad):
    """{Ebenenname: frozenset(Feldnamen)} einer GDAL-Datenquelle.

    Der Plan-OWS braucht die Feldnamen zweimal: der SLD-Weg prueft, welche
    Ebenen ueberhaupt ein aufschrift-Attribut fuehren (Beschriftung), der
    CLASS-Weg verwirft Regeln, deren Filter auf fehlende Felder zeigen
    (siehe _klasse_zur_ebene). Unauffindbare Quellen liefern ein leeres
    Woerterbuch — der Aufrufer entscheidet dann gegen das Extra, nicht
    gegen den Layer."""
    ergebnis = {}
    try:
        datenquelle = DataSource(quell_pfad)
    except Exception:
        return ergebnis
    for ebene in datenquelle:
        try:
            ergebnis[ebene.name] = frozenset(ebene.fields)
        except Exception:
            continue
    return ergebnis


def _ebenen_mit_feld(quell_pfad, feldname):
    """Namen der Ebenen der Datenquelle, die das Attribut feldname fuehren.

    MapServer verweigert das Zeichnen einer OGR-Ebene komplett, wenn eine
    Class-Expression — etwa der dynamische Text einer Beschriftungsregel —
    auf ein fehlendes Attribut zeigt: "msOGRLayerInitItemInfo(): OGR
    error. Invalid Field name: aufschrift" (gemessen MapServer 8.4, am
    Beispielplan ohne aufschrift im Layer XP_PPO). Beschriftungsregeln
    kommen deshalb nur fuer Ebenen ins SLD, die das Attribut wirklich
    haben; dafuer fuehrt jede Datenquelle ihre eigene SLD-Variante."""
    klein = feldname.lower()
    return frozenset(
        name for name, felder in felder_aus_quelle(quell_pfad).items()
        if klein in {f.lower() for f in felder})


def _sichtbar_machen(named_layer):
    """Regeln der Praesentationsobjekte sichtbar und massstabsunabhaengig.

    Zwei Fehlerbilder aus dem WebGIS, beide in der XPlan-SLD angelegt:
    1) Die Punktsymbole der XP_*Praesentationsobjekte sind
       Platzhalterkreise mit fill-opacity 0 — die SE-Vorlagen wollten den
       Text aus den (von se_nach_sld.py verworfenen) TextSymbolizern
       ziehen; ohne Ersatz war der Punkt unsichtbar.
    2) Die MaxScaleDenominator je Planart: XP_PTO fuehrt nur die bp-Regel
       (max 2500) — in den Massstaeben eines FPlan zeichnete MapServer
       damit ueberhaupt keine Punkte. Nach der Zusammenfassung aller
       gleichnamigen NamedLayer in einer Ebene entfernen wir die
       Massstabsgrenzen und lassen doppelte, nun gleich lautende Regeln
       nur einmal zu.
    """
    import copy

    for css in named_layer.iter(SLD_NS + "CssParameter"):
        if css.get("name") == "fill-opacity" and (css.text or "").strip() == "0":
            css.text = "1"
    gesehen = set()
    for fts in list(named_layer.iter(SLD_NS + "FeatureTypeStyle")):
        for regel in list(fts.findall(SLD_NS + "Rule")):
            for tag in ("MaxScaleDenominator", "MinScaleDenominator"):
                grenze = regel.find(SLD_NS + tag)
                if grenze is not None:
                    regel.remove(grenze)
            pruef = copy.deepcopy(regel)
            for tag in ("Name", "Title"):
                el = pruef.find(SLD_NS + tag)
                if el is not None:
                    pruef.remove(el)
            schluessel = ET.tostring(pruef, encoding="unicode")
            if schluessel in gesehen:
                fts.remove(regel)
            else:
                gesehen.add(schluessel)


def sld_fuer_mapfile(sld_pfad=SLD_PFAD, beschriftete_ebenen=frozenset()):
    """Pfad einer SLD-Kopie, in der jeder NamedLayer-Name einmal vorkommt,
    die Ebenen aus beschriftete_ebenen eine Beschriftungsregel haben und
    die Praesentationsobjekte sichtbar gezeichnet werden.

    Die XPlan-SLD legt jeden Praesentationsobjekt-Typ je Planart neu an —
    bp_/fp_/lp_/rp_/so_xp_ppo heissen alle XP_PPO und unterscheiden sich
    nur im MaxScaleDenominator. MapServer's STYLEITEM "sld://" verschaltet
    gleichnamige NamedLayer nicht zu einer Ebene mit mehreren Regeln,
    sondern klont die Ebene je weiteren NamedLayer (gemessen MapServer
    8.4: XP_PPO erzeugte 92 Phantom-Ebenen mit Hex-Namen ohne Name und
    Style in den GetCapabilities — QGIS brach daran ab, das WebGIS
    zeichnete nur die erste Regel). Hier werden die Regeln gleichnamiger
    NamedLayer in den ersten NamedLayer umgesetzt; die zusammengefasste
    Ebene traegt damit alle Regeln. Beschriftet wird jede Ebene, deren
    Daten das Attribut aufschrift fuehren (siehe _ebenen_mit_feld) — im
    FPlan stecken die Aufschriften z. B. auf den Flaechen, nicht nur auf
    den Praesentationsobjekten. Ohne Duplikate, Beschriftungsbedarf oder
    Sichtbarkeitskorrektur und bei Parsefehlern wird der Originalpfad
    zurueckgegeben — der Dienst bleibt in jedem Fall benutzbar. Die
    Kopie liegt, nach Content-Stempel benannt, unter
    MEDIA_ROOT/ows_sldcache.
    """
    try:
        with open(sld_pfad, "rb") as quell:
            inhalt = quell.read()
        wurzel = ET.fromstring(inhalt)
        gruppen = {}
        for named_layer in wurzel.iter(SLD_NS + "NamedLayer"):
            name_el = named_layer.find(SLD_NS + "Name")
            name = (name_el.text or "").strip() if name_el is not None else ""
            gruppen.setdefault(name, []).append(named_layer)
        duplikate = {n: nls for n, nls in gruppen.items() if len(nls) > 1}
        # Ebenen mit aufschrift-Attribut bekommen die Beschriftung
        # (siehe _beschriftungsregel) — aber nur fuer Ebenen, deren Daten
        # das Attribut fuehren (siehe _ebenen_mit_feld), sonst verweigert
        # MapServer den Layer komplett
        ohne_text = {}
        for name, nls in gruppen.items():
            if name not in beschriftete_ebenen:
                continue
            if any(t for nl in nls for t in nl.iter(SLD_NS + "TextSymbolizer")):
                continue
            ohne_text[name] = nls[0]
        praesentations = {n: nls[0] for n, nls in gruppen.items()
                          if n in PRAESENTATIONS_OBJEKTARTEN}
        if not duplikate and not ohne_text and not praesentations:
            return sld_pfad
        eltern = {kind: vater for vater in wurzel.iter() for kind in vater}
        for nls in duplikate.values():
            ziel_fts = nls[0].find(".//" + SLD_NS + "FeatureTypeStyle")
            if ziel_fts is None:
                continue
            for named_layer in nls[1:]:
                for fts in named_layer.iter(SLD_NS + "FeatureTypeStyle"):
                    for regel in list(fts.findall(SLD_NS + "Rule")):
                        ziel_fts.append(regel)
                vater = eltern.get(named_layer)
                if vater is not None:
                    vater.remove(named_layer)
        for name, ziel in ohne_text.items():
            fts = ziel.find(".//" + SLD_NS + "FeatureTypeStyle")
            if fts is not None:
                fts.append(_beschriftungsregel(name))
        # erst nach der Zusammenfassung: die gemischten Regeln der
        # Praesentationsobjekte sichtbar machen und entduplizieren
        for ziel in praesentations.values():
            _sichtbar_machen(ziel)
        for praefix, ns in (("sld", "http://www.opengis.net/sld"),
                            ("ogc", "http://www.opengis.net/ogc"),
                            ("xlink", "http://www.w3.org/1999/xlink")):
            ET.register_namespace(praefix, ns)
        # "v2;" saltet den Stempel: aeltere Cache-Kopien (vor der
        # Sichtbarkeitskorrektur) duerfen nicht weiterverwendet werden
        stempel = hashlib.sha1(inhalt + b"v2;" + ",".join(
            sorted(beschriftete_ebenen)).encode("utf-8")).hexdigest()[:16]
        verzeichnis = os.path.join(str(settings.MEDIA_ROOT), SLD_VERZEICHNIS)
        os.makedirs(verzeichnis, exist_ok=True)
        ziel = os.path.join(verzeichnis, "%s_%s.sld" % (
            os.path.splitext(os.path.basename(sld_pfad))[0], stempel))
        if not os.path.exists(ziel):
            temporar = "%s.tmp%d" % (ziel, os.getpid())
            ET.ElementTree(wurzel).write(temporar, encoding="utf-8")
            os.replace(temporar, ziel)
        return ziel
    except Exception:
        logger.warning("SLD-Zusammenfassung fehlgeschlagen, Original "
                       "wird verwendet", exc_info=True)
        return sld_pfad


def qmlsld_datei_fuer(ebenenname, typ, ordner=QML_SLD_DIR):
    """Pfad der QGIS-SLD-Datei einer Ebene, None wenn der Export keine fuehrt.

    Dateien heissen wie das QML-Vorbild ``Objektart_Geometrie`` (Anhang aus
    QML_SLD_ANHANG); ohne Treffer wird die Namenserweiterung allein versucht.
    Der Ebenenname kommt aus dem GML — dieselbe Pfad-Pruefung wie bei
    _klassen_datei."""
    if not ebenenname or any(t in ebenenname for t in ("/", "\\", "..", "\x00")):
        return None
    anhang = QML_SLD_ANHANG.get(typ)
    for dateiname in (n for n in (
            "%s_%s.sld" % (ebenenname, anhang) if anhang else None,
            "%s.sld" % ebenenname) if n):
        pfad = os.path.join(ordner, dateiname)
        if os.path.isfile(pfad):
            return pfad
    return None


def qmlsld_fuer_mapfile(sld_pfad, ebenenname, felder):
    """Pfad einer Kopie des QGIS-SLD, die MapServer an den echten Daten annimmt.

    Das eingecheckte SLD stammt unveraendert aus dem QGIS-Export; zwei Dinge
    kann es nicht mitbringen, weil sie von den Daten des aufgerufenen Plans
    bzw. vom Auslieferungsort abhaengen:

    1) Regeln, deren ``ogc:PropertyName`` eine Spalte nennt, die die Ebene
       nicht fuehrt, muessen raus. MapServer verwirft nicht etwa nur die
       Regel, sondern entlaesst den ganzen Layer (``Invalid Field name:
       nutzungsform``, gemessen MapServer 8.4 an BP_StrassenVerkehrsFlaeche
       des Beispielplans) — dieselbe Voraussetzung, nach der die Stile
       "mapfile" und "qml" ihre CLASS-Dateien vorauswaehlen
       (siehe _klasse_zur_ebene).
    2) Die ExternalGraphic-Verweise stehen relativ im SLD
       (``symbole/sym_*.svg``), MapServer loest sie aber gegen den mappath
       der Karte auf — der zeigt auf mapserver/sld/ (siehe KARTE_PFADE),
       nicht in den Ordner dieser SLD. Ohne absolute Pfade findet kein
       Planzeichen seine Datei; die Absolutheit ermoeglicht erst ein enges
       VALIDATION-Muster (siehe _mapfile_stil_qmlsld).

    Bearbeitet wird im Rohtext, nicht mit ElementTree: ein Umschreiben
    verliert die Namespace-Deklarationen (aus ``xlink:`` wird ``ns0:``) und
    MapServer weist das Ergebnis als "Invalid SLD document" zurueck
    (gemessen). Ein leeres ``felder`` (unlesbare Quelle) entscheidet wie
    ueberall gegen das Extra, nicht gegen den Layer — es bleibt alles
    stehen. Liefert den Originalpfad, wenn nichts zu aendern war oder etwas
    schiefging; der Dienst zeichnet dann mit dem unveraenderten SLD. Die
    Kopie liegt, nach Content-Stempel benannt, unter
    MEDIA_ROOT/ows_qmlsldcache."""
    try:
        with open(sld_pfad, "rb") as quell:
            inhalt = quell.read()
        text = inhalt.decode("utf-8")
        entfernt = []
        if felder:
            def ohne_fremde(match):
                block = match.group(0)
                for spalte in re.findall(r"<(?:\w+:)?PropertyName>([^<]+)<",
                                         block):
                    if spalte.lower() not in felder:
                        entfernt.append(spalte)
                        return ""
                return block
            # Regeln sind nicht verschachtelt und der Export ist je Datei
            # einheitlich vorformatiert; nicht-gierige Blocksuche ist die
            # schonendste Form der Rohtextbearbeitung.
            text = re.sub(r"[ \t]*<Rule>.*?</Rule>\s*", ohne_fremde, text,
                          flags=re.S)
        # Der Export schreibt die hrefs bereits mit Ordner ("symbole/sym_*.svg",
        # --href-prefix); die Umwandlung haengt nur den Repo-Ordner davor.
        umgeschrieben = [0]

        def absolut(match):
            wert = match.group(1)
            if wert.startswith(("http://", "https://", "/")):
                return match.group(0)
            umgeschrieben[0] += 1
            return 'xlink:href="%s"' % os.path.join(QML_SLD_DIR, wert)

        text = re.sub(r'xlink:href="([^"]*)"', absolut, text)
        if not entfernt and not umgeschrieben[0]:
            return sld_pfad
        # "v1;" saltet den Stempel: Kopien aus frueheren Fassungen der
        # Aufbereitung duerfen nicht weiterverwendet werden
        stempel = hashlib.sha1(
            inhalt + b"|v1;|" + ebenenname.encode("utf-8") + b"|"
            + ",".join(sorted(set(entfernt))).encode("utf-8")).hexdigest()[:16]
        verzeichnis = os.path.join(
            str(settings.MEDIA_ROOT), QML_SLD_VERZEICHNIS)
        os.makedirs(verzeichnis, exist_ok=True)
        ziel = os.path.join(verzeichnis, "%s_%s.sld" % (
            os.path.splitext(os.path.basename(sld_pfad))[0], stempel))
        if not os.path.exists(ziel):
            temporar = "%s.tmp%d" % (ziel, os.getpid())
            with open(temporar, "w", encoding="utf-8") as datei:
                datei.write(text)
            os.replace(temporar, ziel)
        if entfernt:
            logger.info("%s: %d QGIS-SLD-Regel(n) ohne Spalte(n) %s entfallen",
                        ebenenname, len(entfernt),
                        ", ".join(sorted(set(entfernt))))
        return ziel
    except Exception:
        logger.warning("QGIS-SLD-Aufbereitung fehlgeschlagen, Original wird "
                       "verwendet", exc_info=True)
        return sld_pfad


def gml_text_fuer_plan(plan):
    """Aktuelles XPlanung-GML des Plans als Text — derselbe Stand, den die
    Proxy-Route `/bplan/<pk>/xplan/` ausliefert.

    Basis ist das beim Import gespeicherte Original (`xplan_gml`); der Proxy
    ueberschreibt plan-level-Attribute (Name, Nummer, Datumswerte, Anlagen)
    mit den aktuellen Datenbankwerten, so dass Verwalteraenderungen gezeichnet
    werden. Scheitert die Attributauffrischung (defektes XML, unbekannte
    Struktur), wird notfalls das unbearbeitete Original gezeichnet — der
    Dienst bleibt dadurch benutzbar, die Ablehnung wird protokolliert.
    Liefert None, wenn der Plan kein GML traegt."""
    if not getattr(plan, "xplan_gml", None):
        return None
    from xplanung_light.helper.xplanung import XPlanung
    try:
        if plan._meta.model_name == "bplan":
            return XPlanung.proxy_bplan_gml(plan.pk)
        return XPlanung.proxy_fplan_gml(plan.pk)
    except Exception:
        logger.warning(
            "Plan-OWS: Attributauffrischung fuer %s %s fehlgeschlagen, "
            "zeichne Original-GML", plan._meta.model_name, plan.pk,
            exc_info=True)
        return plan.xplan_gml


# Das Proxy-GML liegt pro Anfrage neu berechnet vor; MapServer/OGR lesen
# aber nur Dateien. Der Text landet daher unter MEDIA_ROOT/ows_gmlcache,
# der Dateistempel ist der Content-Hash — eine Attributaenderung des
# Verwalters aendert Text, Stempel und damit alle Cache-Ebenen auf einmal.
GML_VERZEICHNIS = "ows_gmlcache"


def gml_datei_fuer_plan(plan):
    """(Pfad, Stempel) des aktuellen Plan-GML als Datei, sonst None.

    Alte Dateistände desselben Plans werden entfernt; das Schreiben laeuft
    ueber eine temporaere Datei, damit zwei Worker, die denselben Plan
    gleichzeitig bedienen, nie ein halbes GML lesen."""
    text = gml_text_fuer_plan(plan)
    if not text:
        return None
    stempel = hashlib.md5(text.encode("utf-8")).hexdigest()[:16]
    praefix = "%s_%s_" % (plan._meta.model_name, plan.pk)
    verzeichnis = os.path.join(str(settings.MEDIA_ROOT), GML_VERZEICHNIS)
    dateiname = "%s%s.gml" % (praefix, stempel)
    ziel = os.path.join(verzeichnis, dateiname)
    try:
        os.makedirs(verzeichnis, exist_ok=True)
        for alt in os.listdir(verzeichnis):
            if (alt.startswith(praefix) and alt.endswith(".gml")
                    and alt != dateiname):
                try:
                    os.remove(os.path.join(verzeichnis, alt))
                except OSError:
                    pass
        if not os.path.exists(ziel):
            temporar = "%s.tmp%d" % (ziel, os.getpid())
            try:
                with open(temporar, "w", encoding="utf-8") as datei:
                    datei.write(text)
                os.replace(temporar, ziel)
            except OSError:
                if os.path.exists(temporar):
                    try:
                        os.remove(temporar)
                    except OSError:
                        pass
                raise
    except OSError:
        return None
    return ziel, stempel


# Umwandlung nach GeoPackage: gemessen an einem realistischen XPlanGML
# (18 MB, 9850 Features, 19 Objektarten) zeichnet MapServer aus dem GML
# 1,8 s pro GetMap — jedes OGR-Layer parst das XML bei jeder Anfrage neu.
# Aus dem GeoPackage mit R-Raumindex zeichnet dasselbe Mapfile in 0,018 s,
# die Umwandlung kostet einmal 3 s. Sie wird pro Anhangs-Stempel vorgehalten
# (MEDIA_ROOT/ows_vektorcache), ein neuer Upload erzeugt eine neue Datei.
GPKG_VERZEICHNIS = "ows_vektorcache"
GPKG_UMWANDLUNGS_TIMEOUT = 120  # Sekunden


def gpkg_fuer_datei(gml_pfad):
    """Pfad einer GeoPackage-Zwischenablage des Plan-GML, sonst None.

    Die Datei bleibt liegen, bis das GML sich aendert — der Content-Stempel
    steckt im GML-Dateinamen und damit auch im GPKG-Namen; alte Stempel
    desselben Plans werden geloescht. Scheitert die Umwandlung (kein
    ogr2ogr, Zeitlimit, defektes GML), liefert None zurueck und der
    Aufrufer zeichnet direkt aus dem GML — der Dienst bleibt in
    jedem Fall benutzbar.

    Die Dateien liegen unbefristet (Content-Hash-Cache, kein TTL) und
    wachsen mit der Zahl der Plan-GML-Versionen; das Verzeichnis kann man
    jederzeit von Hand leeren, die Dateien werden bei der naechsten
    Anfrage neu erzeugt. Ueber settings.OWS_VEKTOR_GPKG_CACHE = False
    laesst sich die Zwischenablage ganz abschalten — dann zeichnet
    MapServer direkt aus dem GML (gemessen rund hundertmal langsamer).
    """
    if not getattr(settings, "OWS_VEKTOR_GPKG_CACHE", True):
        return None
    quelle = os.path.abspath(gml_pfad)
    if not os.path.exists(quelle):
        return None
    ogr2ogr = shutil.which("ogr2ogr")
    if ogr2ogr is None:
        return None
    # Name aus dem GML-Dateinamen abgeleitet (Plan-Kennung + Content-
    # stempel) — dieselbe Praefix-Logik wie im GML-Cache, damit sich der
    # Bestand pro Plan aufraeumen laesst. Ein Hash der Quellpfad-Kennung
    # wie frueher funktioniert nicht mehr, weil jede GML-Version ihren
    # eigenen Stempel im Namen traegt und die alte Datei sonst unzugeordnet
    # liegen bliebe (im Voll-Lauf gemessen: zwei GPKG-Dateien).
    basis = os.path.splitext(os.path.basename(quelle))[0]
    praefix = basis.rsplit("_", 1)[0] + "_"
    verzeichnis = os.path.join(str(settings.MEDIA_ROOT), GPKG_VERZEICHNIS)
    dateiname = "%s.gpkg" % basis
    ziel = os.path.join(verzeichnis, dateiname)
    if os.path.exists(ziel):
        return ziel
    try:
        os.makedirs(verzeichnis, exist_ok=True)
        for alt in os.listdir(verzeichnis):
            if (alt.startswith(praefix) and alt.endswith(".gpkg")
                    and alt != dateiname):
                try:
                    os.remove(os.path.join(verzeichnis, alt))
                except OSError:
                    pass
        # In eine temporaere Datei mit eindeutiger Endung und umziehen: zwei
        # Worker, die denselben Anhang gleichzeitig umwandeln, schreiben sich
        # nicht ins Gelege. Der Name muss je Bau eindeutig sein — die blasse
        # Prozesskennung teilten sich alle Threads eines Prozesses
        # (runserver malt mit ThreadingWSGIServer, Gunicorn-Worker sind zwar
        # eigene Prozesse, der Dienstfall ist aber gedeckt): zwei gleich-
        # zeitige ogr2ogr-Laeufe schoben einander die Datei unter dem Leib
        # weg und beide Anfragen zeichneten 100x langsamer direkt aus dem
        # GML (gemessen 29.12., Sonde sonde_zwischenablage.py: beide Threads
        # liefern None). mkstemp leiht nur den Namen — ogr2ogr will die Datei
        # selbst anlegen.
        fd, temporar = tempfile.mkstemp(dir=verzeichnis,
                                        prefix=dateiname + ".",
                                        suffix=".tmp")
        os.close(fd)
        os.remove(temporar)
        try:
            subprocess.run(
                [ogr2ogr, "-f", "GPKG", temporar, quelle],
                check=True, capture_output=True,
                timeout=GPKG_UMWANDLUNGS_TIMEOUT)
            _gpkg_mischtypen_ergaenzen(temporar, quelle, ogr2ogr)
            os.replace(temporar, ziel)
            return ziel
        except (subprocess.SubprocessError, OSError):
            if os.path.exists(temporar):
                try:
                    os.remove(temporar)
                except OSError:
                    pass
            return None
    except OSError:
        return None


def _gpkg_mischtypen_ergaenzen(gpkg_pfad, quelle, ogr2ogr):
    """Ebenen nachziehen, denen die Umwandlung die Geometrie gelassen hat.

    Der GML-Treiber deklariert Ebenen mit gemischten Geometrien und
    Tiefenachse als "Unknown|25D" (0x80000000); der GPKG-Treiber kann mit
    diesem Typ nichts anfangen und legt die Ebene ohne Geometriespalte an —
    am FNP Neustadt betraf das 8 von 23 Ebenen (FP_Gruen, FP_Landwirt-
    schaft, SO_Strassenverkehr ...). Fuer diese Ebenen laeuft ogr2ogr mit
    explizitem -nlt nach; der Typ kommt aus der Feature-Stichprobe
    (geometrie_typ_aus_ebene). -nlt PROMOTE_TO_MULTI reicht nicht, es
    ueberschreibt ein Unknown nicht (gemessen)."""
    try:
        quell_ds = DataSource(quelle)
        ziel_ds = DataSource(gpkg_pfad)
    except Exception:
        return
    fehlend = []
    for ebene in quell_ds:
        typ = geometrie_typ_aus_ebene(ebene)
        if not typ or not ebene.num_feat:
            continue
        try:
            ziel_ebene = ziel_ds[ebene.name]
            if ziel_ebene.geom_type is not None:
                continue
        except Exception:
            # Ebene fehlt ganz oder hat keine Geometriespalte (GDAL:
            # "Invalid OGR Integer Type") — beides muss nachgezogen werden
            pass
        fehlend.append((ebene.name, TYP_OGR2OGR[typ]))
    for name, nlt in fehlend:
        try:
            subprocess.run(
                [ogr2ogr, "-f", "GPKG", "-append", "-overwrite",
                 "-nlt", nlt, gpkg_pfad, quelle, name],
                check=True, capture_output=True,
                timeout=GPKG_UMWANDLUNGS_TIMEOUT)
        except (subprocess.SubprocessError, OSError):
            # Ohne Nachzug fehlt die Ebene im Dienst — besser als ein
            # halbfertiges GPKG; die naechste Anfrage versucht es erneut.
            continue


def _typ_ohne_endung(typ):
    """Geometrietyp-Name ohne Tiefenachsen-Endung (Polygon25D -> Polygon).

    XPlanGML fuehrt oft eine Tiefenachse mit (srsDimension="3"); GDAL meldet
    dann Polygon25D/LineString25D/Point25D. MapServer ignoriert Z — die Achse
    darf die Ebene nicht ausfiltern (Importe streichen sie vor dem Speichern,
    rohe GML-Anhaenge nicht)."""
    typ = str(typ or "")
    for _ in range(2):  # maximal zwei Endungen (z. B. "ZM")
        for endung in ("25D", "3D", "ZM", "M", "Z"):
            if typ.endswith(endung):
                typ = typ[:-len(endung)]
                break
    return typ


def _karte_typ(name):
    """MapServer-TYPE aus einem Geometrienamen — auch gemischten oder
    Kurven-Namen — oder None.

    Der GML-Treiber meldet fuer Ebenen mit gemischten Geometrien
    "Unknown (any)" und fuer Kurven "Curve Polygon"; beides steht nicht in
    TYP_KARTE. MapServer zeichnet Kurven als Linienzug, ein Polygon bleibt
    ein Polygon (POLYGON/SURFACE vor CURVE pruefen: "Curve Polygon"
    enthaelt beides, MultiSurface ist flechenhaft)."""
    name = _typ_ohne_endung(str(name).replace("_", "")).upper()
    if "POLYGON" in name or "SURFACE" in name:
        return "POLYGON"
    if "LINE" in name or "CURVE" in name:
        return "LINE"
    if "POINT" in name:
        return "POINT"
    return None


def geometrie_typ_aus_ebene(ebene):
    """MapServer-TYPE ('POLYGON'/'LINE'/'POINT') einer Ebene oder None,
    wenn daraus nicht gezeichnet werden kann.

    Reicht der deklarierte Typ nicht aus (Unknown/gemischt/Kurve),
    entscheiden die ersten Features der Ebene — beim FNP Neustadt waren so
    14 von 23 Ebenen deklariert "Unknown (any)" bzw. "Curve Polygon" und
    fielen sonst ersatzlos weg."""
    try:
        deklariert = ebene.geom_type.name if ebene.geom_type else None
    except Exception:
        # Layer ohne Geometriespalte (z. B. eine GPKG-Tabelle ohne
        # Geometrie, die ogr2ogr aus einem Attribut-Objekttyp erzeugt) —
        # GDAL wirft fuer sie "Invalid OGR Integer Type"; ebenso unbekann-
        # te Enum-Werte wie Unknown|25D. Beides entscheidet die Stichprobe.
        deklariert = None
    typ = TYP_KARTE.get(_typ_ohne_endung(deklariert))
    if typ:
        return typ
    # Unbekannt/gemischt/Kurve: die Features entscheiden lassen. Ueber die
    # Django-Feature-API (feature.geom_type) liefen Kurven- und
    # MultiSurface-Typen als "Unknown" auf — GEOS kennt sie nicht. Also der
    # Roh-Geometriename von OGR (OGR_F_GetGeometryRef +
    # OGR_G_GetGeometryName), der heisst CURVEPOLYGON, MULTISURFACE, ...
    try:
        for i, feature in enumerate(ebene):
            if i >= 10:
                break
            try:
                geometrie = ds_capi.get_feat_geom_ref(feature.ptr)
                if not geometrie:
                    continue
                typ = _karte_typ(geom_capi.get_geom_name(geometrie))
            except Exception:
                continue
            if typ:
                return typ
    except Exception:
        return None
    return None


def ebenen_aus_gml(gml_pfad, objektarten=None):
    """[(Ebenenname, MapServer-TYPE, SRID)] aus dem GML.

    Uebernommen wird nur, was (a) in der Menge der Objektarten mit
    Zeichenvorschrift liegt, (b) mindestens ein Feature traegt und (c) eine
    unterstuetzte Geometrie hat (Polygon/Linie/Punkt). Damit existiert kein
    Layer, der nichts zeichnen koennte. Der SRID kommt aus dem GML selbst —
    XPlanGML steht meist in 25832, die Layer-Deklaration muss dazu passen,
    sonst legt MapServer die UTM-Koordinaten als Grade aus und zeichnet ins
    Leere (gemessen).
    """
    if objektarten is None:
        objektarten = renderbare_objektarten()
    ebenen = []
    try:
        datenquelle = DataSource(gml_pfad)
    except Exception:
        return []
    for ebene in datenquelle:
        if ebene.name not in objektarten:
            continue
        if not ebene.num_feat:
            continue
        typ = geometrie_typ_aus_ebene(ebene)
        if typ is None:
            continue
        try:
            srid = ebene.srs.srid if ebene.srs else -1
        except Exception:
            srid = -1
        ebenen.append((ebene.name, typ, srid if srid > 0 else 4326))
    return ebenen


def _extent_text(plan):
    """Extent (4326) aus dem Geltungsbereich des Plans."""
    if plan.geltungsbereich is None:
        return None
    return " ".join("%.6f" % w for w in plan.geltungsbereich.extent)


def _extent_in_projektion(extent, srid):
    """Extent (in Grad) in die Projektion der Ebene holen.

    MapServer liest wms_extent in der PROJECTION der Ebene und rechnet es fuer
    GetCapabilities nach EPSG:4326 zurueck. Ein in Grad uebergebenes Extent an
    einer Ebene in EPSG:25832 wird dabei als UTM-Koordinate missdeutet und
    landet weit ausserhalb: gemessen am Wuppertaler FPlan warfen alle
    Kind-Ebenen die Ausdehnung lon 4.511319..4.511322, lat 0.000461..0.000463
    aus, der Wurzel-Layer dagegen die richtige (7.014..7.313 / 51.166..51.318)
    — weil dessen Ausdehnung aus der Kartenprojektion (4326) kommt. Clients
    zoomen mit der Angabe ins Leere ("Auf Layer zoomen" in QGIS).

    Eine unbekannte Projektion laesst das Extent unangetastet: eine falsche
    Ausdehnung ist fuer den Client aergerlich, ein fehlender Layer unbrauchbar.
    """
    if not extent or srid in (4326, -1, None):
        return extent
    try:
        x1, y1, x2, y2 = (float(w) for w in extent.split())
        a, b = Point(x1, y1, srid=4326), Point(x2, y2, srid=4326)
        a.transform(srid)
        b.transform(srid)
    except Exception:
        return extent
    return " ".join("%.6f" % w for w in (min(a.x, b.x), min(a.y, b.y),
                                         max(a.x, b.x), max(a.y, b.y)))


def ows_verfuegbar_fuer_plan(plan):
    """True, wenn der vollvektorielle Plan-OWS diesen Plan zeichnen kann:
    oeffentlicher Plan, GML im Modell, mindestens eine renderbare Objektart.
    Das Ergebnis wird kurz gecacht, damit die Plan-Detailseite
    nicht bei jedem Aufruf das GML oeffnet. Defensiv gegen Attrappen ohne
    oeffentlichkeits-Feld: ohne Nachweis kein Link. Auf Wirksamkeit wird
    nicht geprueft (Ausdruckliche Entscheidung vom 21.12.2026): Der
    Plan-OWS soll auch Plaene vor dem Inkrafttretensdatum zeichnen; die
    Regel muss mit views/vollvektoriell.py uebereinstimmen, damit der Link
    der Detailseite nie auf einen 404 zeigt (gemessen am Beispiel
    Alt-Hamborn: Plan ohne inkrafttretens_datum)."""
    if not getattr(plan, "public", False):
        return False
    if not plan_ows_stile():
        # Ohne angebotene Zeichenvorschrift antwortet die Route 404 ("Kein
        # Stil eingerichtet") — die Detailseite darf nicht auf einen Dienst
        # verlinken, den es beim Klick nicht gibt. Derselbe Alt-Hamborn-
        # Fehler wie beim fehlenden Datum, hier ueber die Zeichenvorschrift.
        return False
    datei = gml_datei_fuer_plan(plan)
    if datei is None:
        return False
    gml_pfad, stempel = datei
    schluessel = "plan_ows_verfuegbar_%s_%s" % (plan.pk, stempel)
    wert = cache.get(schluessel)
    if wert is None:
        wert = bool(ebenen_aus_gml(
            gpkg_fuer_datei(gml_pfad) or gml_pfad))
        cache.set(schluessel, wert, 60)
    return wert


# Gelesene Mapfile-Vorlagen, einmal pro Prozess geparst (Schluessel: die
# Aenderungszeiten der Vorlagendateien). Das Parsen mit mappyfile kostet
# ~0,2 s je Datei — bei 18 Layern pro Anfrage waere das der Hauptkosten-
# punkt der Mapfile-Erzeugung (gemessen 4,2 s gesamt, davon 3,4 s fuer
# 18 wiederholte loads der einen Layer-Vorlage).
_VORLAGEN_PUFFER = {}


def _vorlagen_laden():
    """[(MAP-dict, Layer-Vorlage-dict)] aus den Template-Dateien, gecacht."""
    dateien = ("map_plan_vollvektoriell.map", "layer_obj_vollvektoriell.map")
    stempel = tuple(os.path.getmtime(os.path.join(TEMPLAT_DIR, d))
                    for d in dateien)
    if _VORLAGEN_PUFFER.get("stempel") != stempel:
        import mappyfile
        mit_inhalten = {}
        for dateiname in dateien:
            with open(os.path.join(TEMPLAT_DIR, dateiname)) as datei:
                mit_inhalten[dateiname] = mappyfile.loads(datei.read())
        _VORLAGEN_PUFFER.clear()
        _VORLAGEN_PUFFER.update(
            stempel=stempel,
            map=mit_inhalten[dateien[0]],
            layer=mit_inhalten[dateien[1]])
    return _VORLAGEN_PUFFER["map"], _VORLAGEN_PUFFER["layer"]


# ---------------------------------------------------------------------------
# Stil-Auswahl: /bplan/<pk>/ows/<stil>/
# ---------------------------------------------------------------------------

# Die CLASS-Dateien des Stils "mapfile" werden nicht mit mappyfile geparst:
# ein Parse-Aufruf kostet gemessen 200 ms, die 18 Objektarten eines
# Bebauungsplans waeren damit laenger unterwegs als das Zeichnen selbst. Die
# Dateien stammen aus mapserver/sld/se_nach_mapfile.py, ihre Struktur ist
# bekannt — die Bloecke werden als Text aufgeteilt und die Herkunftsvermerke
# im METADATA-Block (se_geometrie, se_felder, se_sizeunits) vorgelesen.
_KLASSEN_PUFFER = {}

# Buchstabe, mit dem der Konverter die von einer Regel verlangte Geometrie
# vermerkt (Punkt/Linie/Flaeche, A = jede)
GEOMETRIE_BUCHSTABE = {"POLYGON": "S", "LINE": "L", "POINT": "P"}


def _klassen_datei(objektart, ordner=SE_KLASSEN_DIR, praefix="se"):
    """[(Metadaten, CLASS-Text)] der Objektart; [] wenn es keine Datei gibt.

    Puffer pro Prozess (Schluessel: Aenderungszeit der Datei) — die Dateien
    sind erzeugt und aendern sich nur bei Katalog-Aktualisierungen.

    `ordner` und `praefix` (ohne Unterstrich: "se", "qml") holen die zweite
    Zeichenvorschrift ins Boot: der "mapfile"-Stil liest `se_`-Vermerke aus
    `mapserver/se_klassen/`, der "qml"-Stil `qml_`-Vermerke aus
    `mapserver/qml_klassen/`. Die Vermerke selbst sind Abschriften der
    Vorlagenherkunft und dienen nur der Vorauswahl (siehe _klasse_zur_ebene)."""
    if not objektart or any(t in objektart for t in ("/", "\\", "..", "\x00")):
        return []          # Ebenennamen kommen aus dem GML — kein Pfad sein
    pfad = os.path.join(ordner, "%s.map" % objektart)
    try:
        stempel = os.path.getmtime(pfad)
    except OSError:
        return []
    schluessel = (praefix, objektart)
    gepuffert = _KLASSEN_PUFFER.get(schluessel)
    if gepuffert is not None and gepuffert[0] == stempel:
        return gepuffert[1]
    try:
        with open(pfad, encoding="utf-8") as datei:
            zeilen = datei.read().splitlines()
    except OSError:
        return []
    klassen = []
    laufend = None
    for zeile in zeilen:
        if laufend is None:
            if zeile == "  CLASS":
                laufend = [zeile]
            continue
        laufend.append(zeile)
        # Der Konverter rueckt METADATA/STYLE/LABEL mit vier Leerzeichen ein,
        # deren Abschluss trifft diese Pruefung nicht — nur der CLASS-Ende.
        if zeile == "  END":
            text = "\n".join(laufend)
            klassen.append((dict(re.findall(r'"(%s_[a-z_]+)" "([^"]*)"' % praefix, text)),
                            text))
            laufend = None
    _KLASSEN_PUFFER[schluessel] = (stempel, klassen)
    return klassen


def _klasse_zur_ebene(meta, typ, felder, praefix="se", text=None):
    """True, wenn die Regel zur Ebene passt (Geometrie und Filterfelder).

    Zwei Gruesnde zum Verwerfen: die Vorlage verlangt eine andere Geometrie,
    als die Ebene liefert (dieselbe Objektart kann in einem Plan flaechig und
    in einem anderen linienhaft vorkommen), und die Regel filtert auf ein
    Attribut, das die Daten nicht fuehren. MapServer lehnt nicht etwa nur die
    Regel ab — eine Expression auf ein fehlendes Feld entlaesst den kompletten
    Layer ("Invalid Field name", gemessen MapServer 8.4), und eine Regel fuer
    die falsche Geometrie zeichnet Planzeichen ins Leere.

    `text` uebergibt den Regeltext. Dann uebernimmt _klasse_zulaessig die
    Feldpruefung, denn die entscheidet sich erst gegen die Daten: eine Regel,
    die auf ein fehlendes Attribut prueft, ob es NULL ist, braucht das
    Attribut nicht — die Bedingung ist fuer jedes Objekt wahr und entfaellt
    (siehe die Vorbemerkung zu NULL und fehlenden Spalten). Sie vorher zu
    verwerfen kostete den Wuppertaler FPlan 16 von 28 Ebenen, darunter die
    1269 Bebauungsflaechen: 17 seiner 18 Regeln pruefen
    "vonGenehmigungAusgenommen", fuehrten aber vor der Korrektur des Erzeugers
    gar keinen Ausdruck und brauchten damit kein einziges Attribut.

    `praefix` (ohne Unterstrich) waehlt die Vermerke der Zeichenvorschrift:
    "se" fuer die SE-Vorlagen des "mapfile"-Stils, "qml" fuer die des neuen."""
    geometrie = meta.get(praefix + "_geometrie", "A")
    if "A" not in geometrie:
        erwartet = GEOMETRIE_BUCHSTABE.get(typ)
        if erwartet is None or erwartet not in geometrie:
            return False
    if text is not None:
        # Die Feldpruefung haette die Regel verworfen, ohne zu fragen, ob ihr
        # Ausdruck das Feld nach der Vereinfachung ueberhaupt noch anspricht
        return True
    for feld in (meta.get(praefix + "_felder") or "").split(","):
        if feld and feld.lower() not in felder:
            return False
    return True


# ---------------------------------------------------------------------------
# Was MapServer 8.4 in CLASS EXPRESSION tatsaechlich parst
#
# Gemessen am vom Generator erzeugten Mapfile von Plan 69 (Ebene XP_PPO, 46
# Punkte), gezaehlt ueber die PNG-Groesse; Eichpunkte: 1582 B = kein Feature,
# 10630 B = alle 46. Erlaubt sind =, AND, OR und "in" mit GENAU EINEM Wert
# ("in (\"a\",\"b\")" wird abgelehnt); Feldverweise muessen in
# Anfuehrungszeichen stehen. Abgelehnt wird — und zwar nicht etwa nur die
# Regel, sondern mit "msEvalExpression: Expression parser error" die ganze
# Ebene, die Anfrage endet bei 0 Bytes Bild:
#     like in jeder Form, =~, IS NULL, BETWEEN, [feld] ohne Anfuehrungszeichen
# Zwei Formen scheitern erst bei der AUSWERTUNG, ein reiner Lastest tauscht
# nicht darueber hinweg (beide parsten, fielen dann aber mit
# msEvalExpression um): `!=` in einer Kette und `NOT IN (...)`.
# NOT schliesslich kennt der Parser nur in eigenen Klammern — gemessen am
# Wuppertaler FNP, Ebene SO_Grenze (11 Grenzen, 600x500 px, Eichpunkte
# 0 px = keine Regel trifft, 6733 px = alle 11 ueber die Fangregel):
#     NOT (A AND B ...)      loadClass(): Unknown identifier
#     NOT (A OR B ...)       loadClass(): Unknown identifier
#     NOT (ein Vergleich)    loadClass(): Unknown identifier
#     (NOT (A AND B ...))    zeichnet 6733 px
#     (NOT (A OR B ...))     zeichnet    0 px  (korrekt: keine passende Grenze)
#     (NOT (ein Vergleich))  zeichnet 6733 px
# Zwei Folgen bestimmen die Gegenmittel:
#   * `=` kennt keine Wildcards: '("[stylesheetId]" = "Symbol*")' trifft 0 von
#     14 Punkten, "= \"9999%haltestelle%\"" ebenfalls 0. Die like-Muster der
#     SE-Vorlagen lassen sich also nicht mechanisch umschreiben, sondern nur
#     gegen die in den Daten wirklich vorhandenen Werte eintauschen.
#   * Eine Klasse OHNE Ausdruck trifft ALLES (10630 B, so viel wie die
#     Volldarstellung). Ein unparbarer Ausdruck darf deshalb nicht bloss
#     gestrichen werden — die Klasse muss als Ganzes entfallen.
# Der Vergleich ist ausserdem gross-/kleinschreibungsempfindlich:
# '("[stylesheetId]" = "symbolparkanlage")' trifft die 14 Punkte nicht.
AUSDRUCK_ZEILE = re.compile(r"(?m)^([ \t]*)EXPRESSION[ \t]+(.*)$")
# Schluesselworte, die der Parser nicht kennt — gesucht, nachdem die
# zitierten Textwerte entfernt sind, damit "= \"a like b\"" nicht taeuscht.
# array( ... ) (und array_length/array_agg) gehoeren seit der Konverter-
# Reparatur dazu: ein array im Ausdruck liess MapServer 8.4 mit
# ``msEvalExpression: Expression parser error`` die ganze Anfrage entlassen
# (gemessen an BP_Wegerecht.map), die Klasse muss also als Ganzes entfallen.
_UNPARBAR = re.compile(r"(?i)\b(?:like|between)\b|=~|\bis\s+null\b"
                       r"|\barray[a-z_]*\s*\(")
_UNZITIERTES_FELD = re.compile(r"\[[^\]]+\]")
_ZITAT = re.compile(r'"[^"]*"')
_LIKE_VERGLEICH = re.compile(r'(?i)"\[([^\]]+)\]"\s+like\s+"([^"]*)"')
# Obergrenze der Werteliste, die ein uebersetztes Muster fuellen darf: eine
# Expression mit tausenden Vergleichspartnern kostet bei jeder Anfrage
# Parse-Zeit, und keine Zeichenvorschrift meint so viele Varianten.
WERT_OBERGRENZE = 40

_WERTE_PUFFER = {}


def _werte_fuer_feld(quell_pfad, ebenenname, feld):
    """Die Werte, die ein Attribut in den Daten wirklich hat; None, wenn sie
    nicht zu ermitteln sind.

    Der "mapfile"-Stil zeichnet aus dem GeoPackage, das der Generator selbst
    angelegt hat — die Attributwerte liegen damit in einer SQLite-Datei und
    sind ohne GDAL-Aufruf gezaehlt (gemessen 3 ms fuer stylesheetId von
    Plan 69). Tabellen- und Spaltennamen behandelt SQLite gross-/klein-
    egal. Gepuffert pro Prozess nach Aenderungszeit der Datei, weil
    derselbe Plan bei jeder Kartenanfrage durch diesen Weg geht."""
    try:
        stempel = os.path.getmtime(quell_pfad)
    except OSError:
        return None
    schluessel = (quell_pfad, stempel, ebenenname.lower(), feld.lower())
    if schluessel in _WERTE_PUFFER:
        return _WERTE_PUFFER[schluessel]
    werte = None
    try:
        bank = sqlite3.connect("file:%s?mode=ro" % quell_pfad, uri=True)
        try:
            werte = [zeile[0] for zeile in bank.execute(
                'SELECT DISTINCT "%s" FROM "%s"'
                % (feld.replace('"', '""'), ebenenname.replace('"', '""')))]
        finally:
            bank.close()
    except Exception:
        logger.debug("Attributwerte von %s.%s nicht ermittelbar",
                     ebenenname, feld, exc_info=True)
    if werte is not None and werte == [feld]:
        # SQLite deutet einen unbekannten Doppelwort-Ausdruck als Textliteral
        # und liefert dann den Spaltennamen zurueck — nicht als Wert werten,
        # sonst entsteht ein Ausdruck, der nach dem Feldnamen selbst filtert
        werte = None
    _WERTE_PUFFER[schluessel] = werte
    return werte


def _wie_like(wert, muster):
    """SQL-LIKE-Deutung eines Musters gegen einen Wert: % fuer beliebige, _
    fuer einzelne Zeichen, Gross-/Kleinschreibung beachtet (gemessen: auch
    MapServers `=` vergleicht gross-/kleinschreibungsempfindlich)."""
    try:
        return re.match("^%s$" % "".join(
            ".*" if z == "%" else "." if z == "_" else re.escape(z)
            for z in muster), wert) is not None
    except re.error:
        return False


def _klammer_ende(text, von):
    """Index hinter der zu text[von] gehoerenden Klammer, None wenn sie fehlt.

    Zitierte Vergleichswerte werden uebersprungen: ein '(' innerhalb von
    '("[name]" = "Bucht (Nord)")' eroffnet keine Gruppe, ein Zaehlen ohne
    die Anfuehrungszeichen zu kennen, verschiebe die Gruppengrenze."""
    tiefe = 0
    i = von
    while i < len(text):
        zeichen = text[i]
        if zeichen == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                i += 1
            if i >= len(text):
                return None                      # offenes Anfuehrungszeichen
        elif zeichen == "(":
            tiefe += 1
        elif zeichen == ")":
            tiefe -= 1
            if tiefe == 0:
                return i + 1
        i += 1
    return None


def _not_einklammern(ausdruck):
    """Jede NOT-Gruppe in ein eigenes Klammerpaar setzen; None, wenn nicht loesbar.

    MapServer 8.4 kennt NOT in einer CLASS nur, wenn die Gruppe des NOT von
    einem eigenen Klammerpaar umfasst ist (gemessen und in der Vorbemerkung
    ueber CLASS EXPRESSION festgehalten). Die drei SE-Vorlagen, die das
    nicht schreiben — SO_Grenze mit seiner Fangregel fuer "Grenze, sonstiges"
    und je einmal FP_Bodenschaetze und FP_TextlicheDarstellungsFlaeche —
    entliessen bisher die ganze Ebene: ein einziger unparbarer Ausdruck
    kostet den Dienst die Antwort, der Wuppertaler FNP antwortete auf
    /fplan/4/ows/mapfile/ mit HTTP 500.

    Das Einklammern ist keine Bedeutungsanderung, sondern dieselbe Auswertung
    in der Form, die der Parser annimmt — gemessen an den 11 Grenzen des
    Wuppertaler Plans: vorher 6733 Pixel ueber die Fangregel, nachher
    dieselben 6733 Pixel.

    Liefert None, wenn ein NOT nicht direkt vor einer geschlossenen Gruppe
    steht ('NOT [feld] = 1', gemessen ebenfalls abgelehnt) oder die Klammerung
    unvollstaendig ist. Dann entfaellt die Klasse als Ganzes — eine Klasse
    ohne Ausdruck wuerde alles treffen.
    """
    grenze = len(ausdruck)
    while True:
        treffer = None
        for match in re.finditer(r"(?i)\bnot\b", ausdruck):
            if match.start() >= grenze:
                break
            treffer = match
        if treffer is None:
            return ausdruck
        grenze = treffer.start()
        if ausdruck[:treffer.start()].count('"') % 2:
            continue                             # "not" in einem Vergleichswert
        start = treffer.start()
        i = treffer.end()
        while i < len(ausdruck) and ausdruck[i].isspace():
            i += 1
        if i >= len(ausdruck) or ausdruck[i] != "(":
            return None
        ende = _klammer_ende(ausdruck, i)
        if ende is None:
            return None
        if ausdruck[:start].rstrip().endswith("(") \
                and ausdruck[ende:].lstrip().startswith(")"):
            continue                             # schon eingeklammert
        ausdruck = (ausdruck[:start] + "(" + ausdruck[start:ende] + ")"
                    + ausdruck[ende:])


# ---------------------------------------------------------------------------
# Was MapServer 8.4 mit NULL und mit fehlenden Spalten tut
#
# Gemessen an FP_BebauungsFlaeche des Wuppertaler FNP (1269 Objekte, Spalte
# sonderNutzung: 1215 x NULL, 54 mit Wert; Eichpunkte derselben Sonde: ohne
# Ausdruck 56897 px, '("[sonderNutzung]" = "1600")' 780 px fuer 25 Objekte):
#
#   Eine Null-Pruefung kennt der Ausdruckparser nicht. Alle Formen parsten
#   nicht und fielen bei msEvalExpression um:
#       [f] IS NULL   [f] NULL   [f] "NULL"   [f] = NULL
#       [f] != NULL   [f] NOT NULL   ISNULL([f])
#   Der OGR-Treiber liefert fuer eine NULL-Zelle den leeren Text, deshalb ist
#   '("[f]" = "")' die einzige Form mit derselben Bedeutung: 54952 von 56897
#   Pixeln — genau die 1215 NULL-Objekte —, '!= ""' die restlichen 2541 px.
#
#   Jede Bedingung auf eine Spalte, die die Ebene nicht fuehrt, entlaesst die
#   ganze Ebene, nicht etwa nur die Regel:
#       msOGRLayerInitItemInfo(): OGR error. Invalid Field name
#   — gemessen auch fuer '("[fehlend]" = "")', der leere Vergleich hilft also
#   nicht. Vor dem Zeichnen muss die Bedingung daher heraus. Was sie bedeutet,
#   steht fest: die Spalte fehlt, ihr Wert ist ueberall der leere Text.
#       IS NULL, = ""    -> wahr   (die Bedingung kann entfallen)
#       = "wert"         -> falsch (trifft kein Objekt)
#       != "wert"        -> wahr
#       like muster      -> wie muster gegen "" antritt
#   Faellt eine Bedingung einer UND-Gruppe falsch aus, ist die ganze Gruppe
#   falsch: die Klasse zeichnet nichts und entfaellt. Uebrig bleibt ein
#   Ausdruck ohne jede Referenz auf eine fehlende Spalte.
#
# Das ist kein Kleinproblem: 91 der 95 Ausdruecke, die der Erzeuger nach der
# Korrektur von PropertyIsNull wieder liefert, enthalten diese Pruefung — die
# Vorlagen sichern damit ab, dass ein Objekt nicht "von Genehmigung
# ausgenommen" ist. In Planen ohne diese Spalte (der Regelfall) waeren sie
# sonst unbrauchbar.
# ---------------------------------------------------------------------------

WAHR = ("wahr",)
FALSCH = ("falsch",)

# Die beiden Formen, die der Erzeuger schreibt: ("[feld]" = "wert") und
# ([feld] = wert). Die Operatoren stehen laenger vor kuerzer, sonst frisst "="
# das ">="; "is null" darf beliebig viel Whitespace zwischen den Woertern haben.
VERGLEICH_MUSTER = re.compile(
    r'^\s*"?\[(?P<feld>[^\]]+)\]?"\s*'
    r'(?P<op>is\s+null|>=|<=|<>|!=|=~|like|=|<|>)'
    r'\s*(?P<wert>.*?)\s*$', re.I)


def _tokenisiere(ausdruck):
    """Vergleichstexte, Klammern und Bindewoerter — oder None bei offenem Zitat.

    Ein Vergleich ist alles zwischen Bindewort und Klammer. Die
    Vergleichswerte stehen in Anfuehrungszeichen und koennen Leerzeichen,
    Klammern und selbst die Bindewoerter enthalten ("Bucht (Nord)", "not"),
    deshalb wird ein zitiertes Stueck als ganzes genommen und daran nicht
    zerteilt."""
    token, wort, i = [], [], 0
    laenge = len(ausdruck)

    def ablage():
        if wort:
            token.append("".join(wort))
            del wort[:]

    while i < laenge:
        zeichen = ausdruck[i]
        if zeichen == '"':
            ende = ausdruck.find('"', i + 1)
            if ende < 0:
                return None
            wort.append(ausdruck[i:ende + 1])
            i = ende + 1
        elif zeichen.isspace():
            ablage()
            i += 1
        elif zeichen in "()":
            ablage()
            token.append(zeichen)
            i += 1
        else:
            wort.append(zeichen)
            i += 1
    ablage()
    return token


def _gruppiere(token):
    """Aneinandergereihte Worttoken zu je einem Vergleich zusammenfassen."""
    erg, lauf = [], []
    for teil in token:
        if teil in ("(", ")") or teil.lower() in ("and", "or", "not"):
            if lauf:
                erg.append(" ".join(lauf))
                del lauf[:]
            erg.append(teil)
        else:
            lauf.append(teil)
    if lauf:
        erg.append(" ".join(lauf))
    return erg


def _lese_faktor(token, i, ende):
    if i >= ende:
        return None, i
    teil = token[i]
    if teil == "(":
        innen, i = _lese_or(token, i + 1, ende)
        if innen is None or i >= ende or token[i] != ")":
            return None, i
        return innen, i + 1
    if teil.lower() == "not":
        innen, i = _lese_faktor(token, i + 1, ende)
        return (None, i) if innen is None else (("not", innen), i)
    if teil in (")", "and", "or"):
        return None, i
    treffer = VERGLEICH_MUSTER.match(teil)
    if not treffer:
        return None, i
    operator = re.sub(r"\s+", " ", treffer.group("op").lower())
    return (("vergl", teil, treffer.group("feld"), operator,
             treffer.group("wert")), i + 1)


def _lese_und(token, i, ende):
    erstes, i = _lese_faktor(token, i, ende)
    if erstes is None:
        return None, i
    teile = [erstes]
    while i < ende and token[i].lower() == "and":
        weiteres, i = _lese_faktor(token, i + 1, ende)
        if weiteres is None:
            return None, i
        teile.append(weiteres)
    return (teile[0] if len(teile) == 1 else ("and", teile)), i


def _lese_or(token, i, ende):
    erstes, i = _lese_und(token, i, ende)
    if erstes is None:
        return None, i
    teile = [erstes]
    while i < ende and token[i].lower() == "or":
        weiteres, i = _lese_und(token, i + 1, ende)
        if weiteres is None:
            return None, i
        teile.append(weiteres)
    return (teile[0] if len(teile) == 1 else ("or", teile)), i


def _entlaste_vergleich(knoten, felder):
    """Ein Vergleich, gegen die Spalten der Ebene entschieden.

    Liefert den Vergleich zurueck (er bleibt stehen), WAHR oder FALSCH."""
    _, text, feld, operator, wert = knoten
    vorhanden = feld.lower() in felder
    if operator == "is null":
        if vorhanden:
            return ('vergl', '("[%s]" = "")' % feld, feld, "=", '""')
        return WAHR
    if vorhanden:
        return knoten
    if operator == "=":
        return WAHR if wert in ('""', "''") else FALSCH
    if operator in ("!=", "<>"):
        return FALSCH if wert in ('""', "''") else WAHR
    if operator == "like":
        return WAHR if _wie_like("", wert.strip('"')) else FALSCH
    # Zahlen- oder Mustervergleich auf einer fehlenden Spalte: nicht
    # entscheidbar, und stehenlassen geht nicht — ein Verweis auf die Spalte
    # entlaesst die ganze Ebene
    return FALSCH


def _entlaste(knoten, felder):
    operator = knoten[0]
    if operator == "vergl":
        return _entlaste_vergleich(knoten, felder)
    if operator == "not":
        return ("not", _entlaste(knoten[1], felder))
    if operator in ("and", "or"):
        return (operator, [_entlaste(teil, felder) for teil in knoten[1]])
    return knoten


def _kuerze(knoten):
    """WAHR- und FALSCH-Teile aus dem Booleschen Baum entfernen."""
    operator = knoten[0]
    if operator in ("wahr", "falsch", "vergl"):
        return knoten
    if operator == "not":
        innen = _kuerze(knoten[1])
        if innen[0] == "wahr":
            return FALSCH
        if innen[0] == "falsch":
            return WAHR
        return ("not", innen)
    teile = [_kuerze(teil) for teil in knoten[1]]
    if operator == "and":
        if any(teil[0] == "falsch" for teil in teile):
            return FALSCH
        teile = [teil for teil in teile if teil[0] != "wahr"]
        if not teile:
            return WAHR
        return teile[0] if len(teile) == 1 else ("and", teile)
    if any(teil[0] == "wahr" for teil in teile):
        return WAHR
    teile = [teil for teil in teile if teil[0] != "falsch"]
    if not teile:
        return FALSCH
    return teile[0] if len(teile) == 1 else ("or", teile)


def _schreibe(knoten):
    """Ausdruckstext in der Form, die MapServer 8.4 annimmt.

    Jede UND- und ODER-Gruppe erhaelt ihr eigenes Klammerpaar, jede NOT-Gruppe
    zusaetzlich das ihre — ohne das Paar um das NOT lehnt loadClass() ab
    (siehe die Vorbemerkung zu CLASS EXPRESSION)."""
    operator = knoten[0]
    if operator == "vergl":
        text = knoten[1]
        # Jeder Vergleich erhaelt sein eigenes Klammerpaar: die Klammern der
        # Vorlage wurden beim Lesen als Gruppierung verbraucht, und ohne sie
        # ist nicht gemessen, dass MapServer die Kette annimmt
        if text.startswith("(") and text.endswith(")"):
            return text
        return "(%s)" % text
    if operator == "not":
        return "(NOT %s)" % _schreibe(knoten[1])
    verbinder = " AND " if operator == "and" else " OR "
    return "(" + verbinder.join(_schreibe(teil) for teil in knoten[1]) + ")"


def _ausdruck_entlasten(ausdruck, felder):
    """Ausdruck ohne Referenzen auf fehlende Spalten — oder None.

    Rueckgaben: der Ausdruckstext ('' wenn die Bedingung fuer jedes Objekt
    wahr ist, die Klasse dann ohne EXPRESSION wie die Vorlage es meint), oder
    None, wenn die Klasse als Ganzes entfallen muss — weil die Bedingung fuer
    kein Objekt wahr ist oder weil der Ausdruck eine fremde Spalte anspricht,
    ohne die MapServer die ganze Ebene entlaesst.

    Ein Ausdruck, den der Leser nicht versteht, bleibt unangetastet, solange
    er nur vorhandene Spalten nennt; das von MapServer erlaubte `in (…)` geht
    auf diesem Weg durch, ohne dass der Leser es zu kennen braucht.
    """
    rohe_token = _tokenisiere(ausdruck)
    if rohe_token is None:
        return None
    token = _gruppiere(rohe_token)
    baum, i = _lese_or(token, 0, len(token))
    if baum is None or i != len(token):
        # Verstanden hat der Leser das nicht — etwa das von MapServer erlaubte
        # "in (…)", das die Vorlagen nie schreiben. Stehenlassen kann nur, was
        # keine fremde Spalte anspricht: ein Verweis darauf entlaesst die ganze
        # Ebene, und ratend umzuschreiben waere schlimmer als nichts zu tun.
        if any(f.lower() not in felder for f in re.findall(r"\[([^\]]+)\]", ausdruck)):
            return None
        return ausdruck
    entlastet = _kuerze(_entlaste(baum, felder))
    if entlastet == baum:
        # Kein Teil war wahr oder falsch, keine Null-Pruefung zu uebersetzen:
        # die Vorlage bleibt Wort fuer Wort stehen, auch in ihrer Klammerung.
        # Der Wiederaufbau ist nur so gut wie sein Leser — wo nichts zu tun
        # war, darf er nichts anfassen.
        return ausdruck
    if entlastet[0] == "falsch":
        return None
    if entlastet[0] == "wahr":
        return ""
    return _schreibe(entlastet)


# Die Wertebereiche der beiden Stricharten. BUTT ist ein Wert fuer die
# Linienenden (LINECAP), nicht fuer die Ecken (LINEJOIN); die SE-Vorlagen der
# XPlanBox schreiben BUTT in beide Felder, weil die SVG-Vorlage
# stroke-linejoin: butt kennt, MapServer aber nicht. Ein einzelner
# ungueltiger Wert kostet die Ebene: getSymbol(): Symbol definition error.
# Parsing error near (BUTT) — gemessen an FP_Wasserwirtschaft.map.
LINECAP_WERTE = {"none", "butt", "square", "round"}
LINEJOIN_WERTE = {"none", "round", "miter", "bevel"}
STRICHART = re.compile(r"(?im)^\s*(LINECAP|LINEJOIN)\s+(\w+)\s*$", re.M)


def _stricharten_berichtigen(text):
    """LINECAP- und LINEJOIN-Zeilen mit Werten ausserhalb ihrer Liste streichen.

    Der Wert ist ungueltig, welche Darstellung gemeint war, ist nicht
    entschieden — SVG kennt fuer die Ecke kein "butt". Also gilt, was auch ohne
    das Schluesselwort gilt: MapServers eigene Voreinstellung. Einen Wert zu
    erfinden (BEVEL statt BUTT) waere eine Zeichnung, die keine Vorlage meint.
    """
    def ersetze(match):
        schluesselwort, wert = match.group(1).upper(), match.group(2).lower()
        erlaubt = LINECAP_WERTE if schluesselwort == "LINECAP" else LINEJOIN_WERTE
        return match.group(0) if wert in erlaubt else ""

    return STRICHART.sub(ersetze, text)


def _klasse_zulaessig(text, quell_pfad, ebenenname, felder):
    """CLASS-Text in einer Form, die MapServer parst — oder None.

    Der Konverter der SE-Vorlagen schreibt Filter, die MapServer 8.4 in einer
    CLASS nicht akzeptiert. Bis hierher reichte das bis in die Produktion:
    /bplan/69/ows/mapfile/ antwortete mit "msEvalExpression: Expression
    parser error. Failed to parse expression: (\"[stylesheetId]\" like
    \"%…\")" und zeichnete kaum etwas, weil ein einziger unparbarer Ausdruck
    die ganze Ebene entlaesst (FPlan 17 zeigte denselben Schaden).

    Gerettet wird, was eine Bedeutung hat: ein `like` auf ein Attribut, das
    die Daten fuehren, wird gegen die tatsaechlich vorhandenen Werte
    getauscht — als ODER-Kette von `=`, weil `in` nur einen Wert annimmt
    (gemessen: 15 von 46 Punkten, genau wie das Muster meint). Entfallen
    muss alles andere Unparbare (=~, IS NULL, BETWEEN, unzitiertes [feld])
    sowie jede like-Regel, deren Muster auf keinen Wert der Daten passt;
    dazu zaehlen die 32 UUID-Muster der Vorlagen, die kein Plan fuehrt."""
    treffer = AUSDRUCK_ZEILE.search(text)
    if not treffer:
        return text                      # Regel ohne Ausdruck: zeichnet alles
    einrueckung, ausdruck = treffer.group(1), treffer.group(2).strip()
    gescheitert = False

    def ersetze(match):
        nonlocal gescheitert
        feld, muster = match.group(1), match.group(2)
        if feld.lower() not in felder:
            gescheitert = True
            return ""
        werte = _werte_fuer_feld(quell_pfad, ebenenname, feld)
        if werte is None:
            gescheitert = True
            return ""
        passende = sorted({w for w in werte
                           if w is not None and _wie_like(w, muster)})
        if not passende or len(passende) > WERT_OBERGRENZE:
            gescheitert = True
            return ""
        if any('"' in w or "\n" in w for w in passende):
            # MapServer-Texte werden in einfache Anfuehrungszeichen gesetzt;
            # wie (und ob) ein eingebettetes Zeichen zu escapen waere, ist
            # nicht gemessen — statt eines ratenden Ausdrucks entfaellt die
            # Regel, die einen solchen Wert filtern will
            gescheitert = True
            return ""
        # in Klammern: der Vergleich steht oft in NOT (...) oder einer OR-Kette
        return "(%s)" % " OR ".join('"%s" = "%s"' % ("[" + feld + "]", w)
                                    for w in passende)

    if _LIKE_VERGLEICH.search(ausdruck):
        ausdruck = _LIKE_VERGLEICH.sub(ersetze, ausdruck)
        if gescheitert:
            return None
    # Null-Pruefungen in die einzige Form bringen, die MapServer dafuer kennt,
    # und Bedingungen uber Spalten aufloesen, die die Ebene nicht fuehrt
    ausdruck = _ausdruck_entlasten(ausdruck, felder)
    if ausdruck is None:
        return None
    if not ausdruck:
        # Die Bedingung ist fuer jedes Objekt wahr — die Zeile entfaellt, die
        # Klasse bleibt und zeichnet alles, wie die Vorlage es meint
        ende = treffer.end()
        if text[ende:ende + 1] == "\n":
            ende += 1
        return _stricharten_berichtigen(text[:treffer.start()] + text[ende:])
    ausdruck = _not_einklammern(ausdruck)
    if ausdruck is None:
        return None
    ohne_werte = _ZITAT.sub("''", ausdruck)
    if _UNPARBAR.search(ohne_werte) or _UNZITIERTES_FELD.search(ohne_werte):
        return None
    return _stricharten_berichtigen(
        text[:treffer.start()] + einrueckung + "EXPRESSION " + ausdruck
        + text[treffer.end():])


_FRAGMENT_PUFFER = {}

# Zeilen, die einen STYLE- bzw. LABEL-Block einer Regel eroeffnen (der
# Konverter rueckt sie mit vier Leerzeichen ein)
LABEL_ZEILE = re.compile(r"(?m)^    LABEL$")
STYLE_ZEILE = re.compile(r"(?m)^    STYLE$")


def _fragment(name):
    """Text eines Mapfile-Fragments aus dem Vorlagenverzeichnis, '' wenn es
    die Datei nicht gibt. Gecacht pro Prozess nach Aenderungszeit."""
    pfad = os.path.join(TEMPLAT_DIR, name)
    try:
        stempel = os.path.getmtime(pfad)
    except OSError:
        return ""
    gepuffert = _FRAGMENT_PUFFER.get(name)
    if gepuffert is None or gepuffert[0] != stempel:
        try:
            with open(pfad, encoding="utf-8") as datei:
                _FRAGMENT_PUFFER[name] = (stempel, datei.read().rstrip("\n"))
        except OSError:
            return ""
        gepuffert = _FRAGMENT_PUFFER[name]
    return gepuffert[1]


def _klasse_vervollstaendigen(text, label_text, stil_text):
    """Regel-Text mit LABEL und STYLE, wo die SE-Vorlage sie nicht mitbringt.

    Zwei Luecken, beide gemessen an MapServer 8.4:

    1) MapServer zeichnet ein Feature mit genau EINER Klasse (shape.classindex
       traegt eine einzige Kennung). Eine eigene CLASS allein fuer die
       Beschriftung wird deshalb nie ausgewaehlt, sobald vorher eine Regel
       passt — der Text muss sich an die vorhandenen Regeln haengen, und zwar
       nur an die ohne eigenen Text (sonst erschiene jede Aufschrift doppelt).
    2) Eine CLASS ohne STYLE wird gar nicht erst ausgewaehlt. Die SE-Vorlagen
       fuehren aber reine Textregeln (schriftinhalt der Praesentationsobjekte)
       — die zeichneten nie, ohne dass ein Fehler fiele.
    """
    if label_text and not LABEL_ZEILE.search(text):
        text = text[:text.rindex("\n  END")] + "\n" + label_text + "\n  END"
    if stil_text and not STYLE_ZEILE.search(text):
        text = text[:text.rindex("\n  END")] + "\n" + stil_text + "\n  END"
    return text


def _setze_bloeche(block_text, einhaengsel):
    """Rohe Textbloecke vor das abschliessende END eines Blocks setzen.

    mappyfile kann kein Rohtextfragment in einen dict-Zustand haengen, und
    die CLASS-Dateien noch einmal zu parsen und zu dumpen kostet mehr als
    die ganze Anfrage (siehe _klassen_datei). Eingesetzt wird vor der
    letzten END-Zeile — die schliesst den Block selbst, nicht einen seiner
    Unterblocke (deren END steht frueher)."""
    zeilen = block_text.rstrip().splitlines()
    for i in range(len(zeilen) - 1, -1, -1):
        if zeilen[i].strip().upper() == "END":
            return "\n".join(zeilen[:i] + einhaengsel + zeilen[i:]) + "\n"
    return block_text.rstrip() + "\n"


def _layer_text(mappyfile, layer, klassen_texte):
    """LAYER-Block-Text mit eingehaengten CLASS-Bloecken.

    Das MAP-Gehaeuse, das mappyfile um einen einzelnen Layer legt, muss
    vorher ab: sonst landeten die Regeln im MAP statt im LAYER."""
    zeilen = mappyfile.dumps(
        {"__type__": "map", "layers": [layer]}, indent=2).splitlines()
    if zeilen and zeilen[0].strip().upper() == "MAP":
        zeilen = zeilen[1:]
    while zeilen and not zeilen[-1].strip():
        zeilen.pop()
    if zeilen and zeilen[-1].strip().upper() == "END":
        zeilen.pop()          # der MAP-Abschluss, nicht der des Layers
    return _setze_bloeche("\n".join(zeilen), klassen_texte)


def _mapfile_stil_sld(plan, ows_uri, kontext):
    """Zeichenvorschrift aus dem SLD des Repos (STYLEITEM "sld://…")."""
    import copy

    import mappyfile
    map, layer_vorlage, ebenen, quell_pfad, extent = kontext
    # Beschriftungsregeln nur fuer Ebenen, deren Daten das Attribut fuehren
    sld_pfad = "sld://" + sld_fuer_mapfile(
        beschriftete_ebenen=_ebenen_mit_feld(quell_pfad, "aufschrift"))
    for ebenenname, typ, srid in ebenen:
        # copy.deepcopy statt mappyfile.loads(mappyfile.dumps(...)):
        # jedes loads parst den Template-Text neu (gemessen 0,19 s je Layer,
        # 18 Layer = 3,4 s pro Mapfile). Der Deepcopy der eingelesenen Vorlage
        # kostet 0,001 s und liefert denselben dict-Zustand.
        layer = copy.deepcopy(layer_vorlage)
        layer["name"] = ebenenname
        layer["type"] = typ
        layer["connection"] = quell_pfad
        layer["data"] = ebenenname
        layer["styleitem"] = sld_pfad
        layer["projection"] = ["init=epsg:%d" % srid]
        layer["metadata"]["wms_title"] = ebenenname
        # Geltungsbereich des Plans als Layer-Extent — Clients zoomen damit
        # den Plan aus, nicht einzelne Objektarten
        layer["metadata"]["wms_extent"] = _extent_in_projektion(extent, srid)
        map["layers"].append(layer)
    if not map["layers"]:
        return None
    return mappyfile.dumps(map)


def _mapfile_stil_se_klassen(plan, ows_uri, kontext):
    """Zeichenvorschrift aus den CLASS-Dateien der SE-Vorlagen der XPlanBox.

    Gegenueber dem SLD-Weg gewinnt MapServer hier die deegree-Erweiterungen
    zurueck, die ein SLD nicht tragen kann: sed:PerpendicularOffset (OFFSET),
    GraphicStroke-Gaenge (GAP), Strichmuster (PATTERN), Groessen in Metern
    (SIZEUNITS METERS) und Halo-Beschriftung. Dafuer entfallen die
    nachtraeglichen Korrekturen des SLD-Wegs — die Regeln stammen unveraendert
    aus den Vorlagen und werden nur zur Laufzeit bereinigt
    (siehe _klasse_zur_ebene)."""
    import copy

    import mappyfile
    map, layer_vorlage, ebenen, quell_pfad, extent = kontext
    # Planzeichen (SVG/PNG) — die IMAGE-Pfade der Datei sind relativ zum
    # mappath, den der View mit KARTE_PFADE auf mapserver/sld/ setzt
    map["symbolset"] = SYMBOLSET_PFAD
    felder_pro_ebene = felder_aus_quelle(quell_pfad)
    stil_text = _fragment("style_unsichtbar_vollvektoriell.map")
    layer_texte = []
    for ebenenname, typ, srid in ebenen:
        felder = {f.lower() for f in felder_pro_ebene.get(ebenenname, ())}
        # Beschriftung nur fuer Ebenen, deren Daten das Attribut fuehren —
        # ein Text auf einem fehlenden Feld entlaesst den ganzen Layer
        # (siehe _ebenen_mit_feld)
        label_text = (_fragment("label_aufschrift_vollvektoriell.map")
                      if "aufschrift" in felder else "")
        klassen_texte, meter, verworfen = [], False, 0
        for meta, text in _klassen_datei(ebenenname):
            if not _klasse_zur_ebene(meta, typ, felder, text=text):
                continue
            zulaessig = _klasse_zulaessig(text, quell_pfad, ebenenname, felder)
            if zulaessig is None:
                # Ausdruck, den MapServer nicht parst. Die Klasse muss als
                # Ganzes entfallen: eine Klasse ohne Ausdruck trifft alles
                # (gemessen 10630 B wie die Volldarstellung)
                verworfen += 1
                continue
            klassen_texte.append(
                _klasse_vervollstaendigen(zulaessig, label_text, stil_text))
            if meta.get("se_sizeunits") == "METERS":
                meter = True
        if verworfen:
            logger.info("%s: %d Regel(n) mit von MapServer 8.4 nicht "
                        "parbarem Ausdruck entfallen", ebenenname, verworfen)
        if not klassen_texte:
            # keine passende Zeichenvorschrift: der Layer koennte nichts
            # zeichnen und soll deshalb auch nicht publiziert werden
            if verworfen:
                logger.warning("%s: alle Regeln entfallen, der Layer wird "
                               "nicht publiziert", ebenenname)
            continue
        layer = copy.deepcopy(layer_vorlage)
        # Zeichenvorschrift kommt aus den CLASS-Bloecken, nicht aus dem SLD
        layer.pop("styleitem", None)
        layer["name"] = ebenenname
        layer["type"] = typ
        layer["connection"] = quell_pfad
        layer["data"] = ebenenname
        layer["projection"] = ["init=epsg:%d" % srid]
        layer["metadata"]["wms_title"] = ebenenname
        layer["metadata"]["wms_extent"] = _extent_in_projektion(extent, srid)
        if meter:
            # die SE-Maesse sind Meter (Druckmasstab) — ohne diese Angabe
            # laege MapServer 2,8 auf einen Pixel und die Planzeichen
            # verschwinden (gemessen MapServer 8.4)
            layer["sizeunits"] = "METERS"
        layer_texte.append(_layer_text(mappyfile, layer, klassen_texte))
    if not layer_texte:
        return None
    return _setze_bloeche(mappyfile.dumps(map), layer_texte)


# ---------------------------------------------------------------------------
# Stil "qml": CLASS-Dateien aus den QGIS-Zeichenvorschriften des xplan-reader
# ---------------------------------------------------------------------------

# Ein Vergleich im Ausdruck eines QML-Regeltextes: das Feld in eckigen
# Klammern, der Wert zitiert oder als Zahl. Der Konverter laesst beide Formen
# stehen, welche passt, weiss allein die Spalte in den Daten.
_VERGLEICH = re.compile(
    r"\[([A-Za-z_][A-Za-z0-9_]*)\]\s*(!=|<>|<=|>=|=|<|>)\s*('(?:[^']|'')*'|[^\s)]+)")
# Die eq/ne-Form mit zitiertem Feld — die einzige, die MapServer 8.4 fuer
# Textvergleiche annimmt (gemessen: ``[f] = 'text'`` ist ein yyparse-Fehler,
# der die ganze Anfrage entlaesst; ``('[f]' eq 'text')`` parst und trifft).
_VERGLEICH_WORT = re.compile(
    r"'\[([A-Za-z_][A-Za-z0-9_]*)\]'\s*(eq|ne|gt|lt|ge|le)\s*"
    r"('(?:[^']|'')*'|[^\s)]+)", re.I)
_WORT_OPERATUR = {"eq": "=", "ne": "!=", "gt": ">", "lt": "<", "ge": ">=",
                  "le": "<="}
# Rueckrichtung: Grundform in das MapServer-Grammatikwort der eq/ne-Form
_OPERATUR_WORT = {"=": "eq", "!=": "ne", "<>": "ne", "<": "lt", "<=": "le",
                  ">": "gt", ">=": "ge"}

_TYP_PUFFER = {}


def _typ_fuer_feld(quell_pfad, ebenenname, feld):
    """Der Datentyp, den eine Spalte in den Daten hat ('integer', 'real',
    'text'), oder None, wenn er nicht zu ermitteln ist — auch fuer eine
    Spalte, die die Tabelle nicht fuehrt.

    MapServer vergleicht `=` typstreng: ein ``[zweckbestimmung] = '1000'``
    gegen eine integer-Spalte trifft nie — und die Regel zeichnet stillschwei-
    gend nichts. Der QML-Konverter kennt die Daten nicht (er arbeitet allein
    aus den Vorlagen), also entscheidet hier die GeoPackage-Zwischenablage.
    Gepuffert pro Prozess nach Aenderungszeit der Datei, wie _werte_fuer_feld."""
    try:
        stempel = os.path.getmtime(quell_pfad)
    except OSError:
        return None
    schluessel = (quell_pfad, stempel, ebenenname.lower(), feld.lower())
    if schluessel in _TYP_PUFFER:
        return _TYP_PUFFER[schluessel]
    typ = None
    try:
        bank = sqlite3.connect("file:%s?mode=ro" % quell_pfad, uri=True)
        try:
            # Die Spalte muss wirklich in der Tabelle stehen. SQLite deutet
            # eine unbekannte doppelt zitierte Kennung als Zeichenkette —
            # `SELECT typeof("schriftinhalt")` antwortet dann mit 'text' statt
            # zu scheitern (gemessen). Ohne diese Vorpruefung erhielte ein
            # Vergleich auf eine erfundene Spalte einen Textwert verpasst.
            spalten = {r[1].lower() for r in bank.execute(
                'PRAGMA table_info("%s")' % ebenenname.replace('"', '""'))}
            if feld.lower() in spalten:
                zeile = bank.execute(
                    'SELECT typeof("%s") FROM "%s" WHERE "%s" IS NOT NULL LIMIT 1'
                    % (feld.replace('"', '""'), ebenenname.replace('"', '""'),
                       feld.replace('"', '""'))).fetchone()
                if zeile:
                    typ = zeile[0]
        finally:
            bank.close()
    except Exception:
        logger.debug("Spaltentyp von %s.%s nicht ermittelbar",
                     ebenenname, feld, exc_info=True)
    _TYP_PUFFER[schluessel] = typ
    return typ


def _ausdruck_typgerecht(ausdruck, quell_pfad, ebenenname):
    """Vergleichswerte an den Spaltentyp der Daten angepasst.

    Gemessen an Plan 69: die QML-Regel ``([zweckbestimmung]=1000)`` trifft die
    44 Baugebietsflaechen nur, wenn die Zahl unzitierter bleibt, als
    ``'1000'`` verglichen trifft sie keine einzige.

    Und gemessen an MapServer 8.4 mit Sondenbanken (je Form ein eigener
    Prozess): an einer TEXT-Spalte ist ``[f] = 'text'`` ein yyparse-Fehler,
    der die ganze Anfrage entlaesst — dort trifft nur die eq/ne-Form mit
    zitiertem Feld ``('[f]' eq 'text')``. An einer INTEGER-Spalte meldet
    dieselbe Form bei LEEREM Wert ``Invalid Field name`` und entlaesst die
    Ebene; dort trifft die NULL-Zeile stattdessen die unqutierte Null
    ``[f] = 0`` (NULL verhaelt sich in OGR/GPKG wie 0, gemessen: ``<= 0``
    und ``= 0`` treffen sie, ``> 0`` und ``!= 0`` nicht). Ist der Typ nicht
    zu ermitteln, fuehrt am leeren Wert ebenfalls die Null vorbei: die
    eq/ne-Form kann an einer Integer-Spalte die ganze Ebene toeten, die
    numerische Form ist an jeder Spalte atleast parbar."""
    def anpassung(feld, operator, inhalt):
        """(operator, wert) fuer die unqutierte Grundform, oder None, wenn
        nur die eq/ne-Form mit zitiertem Feld in Frage kommt."""
        typ = _typ_fuer_feld(quell_pfad, ebenenname, feld)
        if typ == "text":
            return None
        if inhalt == "":
            # leerer Wert: an Integer-Spalten toetet die eq/ne-Form die ganze
            # Ebene (Invalid Field name, gemessen) — die unqutierte Null
            # trifft dort nachweislich die NULL-Zeile wie die Leerstring-Zeile
            return operator, "0"
        if typ is None or typ in ("integer", "real"):
            try:
                float(inhalt)
            except ValueError:
                return None              # Textwert: nur die eq/ne-Form parst
            return operator, inhalt
        return None

    def ersetze(match):
        feld, operator, wert = match.group(1), match.group(2), match.group(3)
        inhalt = wert.strip("'") if wert.startswith("'") else wert
        getragen = anpassung(feld, operator, inhalt)
        if getragen is not None:
            return "[%s] %s %s" % (feld, getragen[0], getragen[1])
        # Grundform mit zitiertem Text ist an TEXT-Spalten ein yyparse-Fehler
        # (gemessen) — in die eq/ne-Form hinueberretten statt zu verlieren
        return "('[%s]' %s '%s')" % (feld, _OPERATUR_WORT[operator],
                                     inhalt.replace("'", "''"))

    def ersetze_wort(match):
        feld, wort, wert = match.group(1), match.group(2).lower(), match.group(3)
        inhalt = wert.strip("'") if wert.startswith("'") else wert
        getragen = anpassung(feld, _WORT_OPERATUR[wort], inhalt)
        if getragen is not None:
            return "[%s] %s %s" % (feld, getragen[0], getragen[1])
        return match.group(0)            # eq/ne-Form ist an TEXT-Spalten richtig

    ausdruck = _VERGLEICH.sub(ersetze, ausdruck)
    return _VERGLEICH_WORT.sub(ersetze_wort, ausdruck)


def _ganze_klammer(text):
    """Steckt der Ausdruck in EINEM Klammerpaar (ausserhalb von
    Anfuehrungszeichen)? MapServer zieht vor dem Parsen das erste `(` und das
    letzte `)` ab — gemessen sonde_klammer.py: `(([f]=1)) AND ('[g]' eq 'x')`
    beginnt und endet mit einer Klammer, verliert so ihr Gleichgewicht und
    entlaesst die Anfrage mit yyparse-Fehler, waehrend dasselbe in EIN Paar
    gefasst parst und zeichnet. Nur was dem ersten `(` auch das letzte `)`
    zuordnet, ist sicher eingeklammert."""
    if not (text.startswith("(") and text.endswith(")")):
        return False
    tiefe, im_zitat, i = 0, False, 0
    while i < len(text):
        zeichen = text[i]
        if im_zitat:
            if zeichen == "'":
                if i + 1 < len(text) and text[i + 1] == "'":
                    i += 1              # '' ist ein echtes Anfuehrungszeichen
                else:
                    im_zitat = False
        elif zeichen == "'":
            im_zitat = True
        elif zeichen == "(":
            tiefe += 1
        elif zeichen == ")":
            tiefe -= 1
            if tiefe == 0 and i != len(text) - 1:
                return False            # das erste Paar schliesst frueher
        i += 1
    return tiefe == 0


def _klasse_zulaessig_qml(text, quell_pfad, ebenenname):
    """CLASS-Text in einer Form, die MapServer parst — oder None.

    Der QML-Weg braucht einen eigenen Waelter, weil seine Feldschreibweise
    eine andere ist als die der SE-Vorlagen: ``([feld] = 1000)`` parst und
    zeichnet (gemessen MapServer 8.4), ``"feld" = 1000`` und ein [feld] ohne
    Klammern um den ganzen Ausdruck scheitern. Der Waelter des "mapfile"-Stils
    (_klasse_zulaessig) verwirft unklammerte Feldverweise — fuer die QML-Regeln
    waeren sie zu viel.

    Wie dort gilt: unparbare Schluesselwoerter (like, between, IS NULL, =~)
    lassen die Klasse als Ganzes entfallen, denn eine Klasse ohne Ausdruck
    zeichnet alles."""
    treffer = AUSDRUCK_ZEILE.search(text)
    if not treffer:
        return text
    einrueckung, ausdruck = treffer.group(1), treffer.group(2).strip()
    if _UNPARBAR.search(_ZITAT.sub("''", ausdruck)):
        return None
    if not _ganze_klammer(ausdruck):
        # Ohne die Klammern liest MapServer den Ausdruck als Regex gegen den
        # CLASSITEM: 'getSymbol(): Symbol definition error' (gemessen); ohne
        # das EINE aeussere Paar zieht der Parser beim Auswerten Klammerreste
        # ab und entlaesst die Anfrage (yyparse-Fehler, gemessen
        # sonde_klammer.py)
        ausdruck = "(%s)" % ausdruck
    ausdruck = _ausdruck_typgerecht(ausdruck, quell_pfad, ebenenname)
    return (text[:treffer.start()] + einrueckung + "EXPRESSION " + ausdruck
            + text[treffer.end():])


# Die Zeichnungreihenfolge der Objektarten, wie der xplan-reader sie in
# QGIS aufbaut: `xplan_reader.py` fuegt die Ebenen in dieser Listenreihenfolge
# ein (Kommentar dort: "ganz oben hier der unterste in QGIS angezeigte Layer")
# — MapServer malt LAYER-Blocks in derselben Reihenfolge (spaetere oben),
# also ist dies die Reihenfolge der LAYER-Blöcke im erzeugten Mapfile.
# uebernommen aus xplan-reader (kreis-viersen/xplan-reader, GPL v3); Liste
# nachgefuehrt dem Objektartenkatalog 5.3 (xleitstelle.de). Zwei Korrekturen
# beim Uebernehmen: die plugin-eigenen Doppel-Ebenen "BP_BaugebietsTeilFlaeche-
# Geometrie"/"-Beschriftung" sind laut xplan_reader.py Zeile 381-386 dieselbe
# Objektart (ihre Position gilt fuer BP_BaugebietsTeilFlaeche), und das
# Tippfehler-Duplikat "RP_ Windenergienutzung" (mit Leerzeichen) ist
# RP_Windenergienutzung. Objektarten ohne Eintrag — etwa ganz neue — bleiben
# stabil am Ende, in GML-Reihenfolge.
QML_EBENEN_REIHENFOLGE = (
    "SO_Plan", "SO_Bereich", "RP_Plan",
    "RP_Bereich", "RP_Forstwirtschaft", "RP_Landwirtschaft",
    "RP_WohnenSiedlung", "RP_ZentralerOrt", "RP_Gewaesser",
    "RP_Freiraum", "RP_IndustrieGewerbe", "RP_Luftverkehr",
    "RP_Schienenverkehr", "RP_Siedlung", "RP_Wasserverkehr",
    "RP_Entsorgung", "RP_Erholung", "RP_NaturLandschaft",
    "RP_Achse", "RP_Bodenschutz", "RP_Einzelhandel",
    "RP_Energieversorgung", "RP_Entwicklungsschwerpunkte", "RP_FreizeitErholung",
    "RP_Funktionszuweisung", "RP_GemeindeFunktionSiedlungsentwicklung", "RP_GenerischesObjekt",
    "RP_GruenzugGruenzaesur", "RP_Hochwasserschutz", "RP_Klimaschutz",
    "RP_Kommunikation", "RP_Kulturlandschaft", "RP_Laermschutzbereich",
    "RP_Planungsraum", "RP_RadwegWanderweg", "RP_Raumkategorie",
    "RP_Rohstoffsicherung", "RP_SonstigeInfrastruktur", "RP_SonstigeSiedlungsstruktur",
    "RP_SonstigerFreiraumschutz", "RP_SonstigerSiedlungsbereich", "RP_SonstVerkehr",
    "RP_SozialeInfrastruktur", "RP_Sportanlage", "RP_Strassenverkehr",
    "RP_Verkehr", "RP_VorbHochwasserschutz", "RP_Wasserwirtschaft",
    "RP_Windenergie", "RP_Windenergienutzung", "RP_Sperrgebiet",
    "RP_Geometrieobjekt", "RP_Legendenobjekt", "RP_Objekt",
    "RP_Rohstoff", "RP_LaermschutzBauschutz", "RP_Wasserschutz",
    "RP_ErneuerbareEnergie", "RP_NaturschutzrechtlichesSchutzgebiet", "RP_Grenze",
    "FP_Plan", "FP_Bereich", "FP_Flaechenschlussobjekt",
    "FP_FlaecheOhneDarstellung", "FP_WaldFlaeche", "FP_LandwirtschaftsFlaeche",
    "FP_Landwirtschaft", "FP_Gruen", "FP_Strassenverkehr",
    "FP_BebauungsFlaeche", "FP_Gewaesser", "FP_VerEntsorgung",
    "FP_Gemeinbedarf", "FP_SpielSportanlage", "BP_Plan",
    "BP_PlanArt", "BP_Bereich", "BP_GewaesserFlaeche",
    "BP_WaldFlaeche", "BP_Landwirtschaft", "BP_LandwirtschaftsFlaeche",
    "BP_StrassenVerkehrsFlaeche", "SO_Strassenverkehr", "BP_GruenFlaeche",
    "BP_BaugebietsTeilFlaeche", "BP_GemeinbedarfsFlaeche", "BP_KleintierhaltungFlaeche",
    "BP_SpielSportanlagenFlaeche", "BP_VerEntsorgung", "BP_VerkehrsflaecheBesondererZweckbestimmung",
    "BP_AbgrabungsFlaeche", "BP_SchutzPflegeEntwicklungsFlaeche", "BP_AufschuettungsFlaeche",
    "BP_AbstandsFlaeche", "BP_AusgleichsFlaeche", "BP_BodenschaetzeFlaeche",
    "BP_GenerischesObjekt", "BP_BesondererNutzungszweckFlaeche", "BP_ErhaltungsBereichFlaeche",
    "BP_FoerderungsFlaeche", "BP_GebaeudeFlaeche", "BP_GemeinschaftsanlagenFlaeche",
    "FP_KeineZentrAbwasserBeseitigungFlaeche", "FP_Kennzeichnung", "FP_Bodenschaetze",
    "FP_AnpassungKlimawandel", "FP_GenerischesObjekt", "FP_AusgleichsFlaeche",
    "FP_VorbehalteFlaeche", "BP_WasserwirtschaftsFlaeche", "BP_NebenanlagenFlaeche",
    "BP_PersGruppenBestimmteFlaeche", "BP_Strassenkoerper", "BP_TechnischeMassnahmenFlaeche",
    "BP_UeberbaubareGrundstuecksFlaeche", "BP_NichtUeberbaubareGrundstuecksflaeche", "BP_NebenanlagenAusschlussFlaeche",
    "BP_AbstandsMass", "BP_FreiFlaeche", "FP_DarstellungNachLandesrecht",
    "FP_Flaechenobjekt", "FP_Geometrieobjekt", "FP_Linienobjekt",
    "FP_Objekt", "FP_Punktobjekt", "FP_Ueberlagerungsobjekt",
    "FP_TextlicheDarstellungsFlaeche", "FP_TextAbschnittFlaeche", "FP_ZentralerVersorgungsbereich",
    "BP_AnpflanzungBindungErhaltung", "BP_AusgleichsMassnahme", "BP_BereichOhneEinAusfahrtLinie",
    "BP_EinfahrtPunkt", "BP_EingriffsBereich", "BP_FestsetzungNachLandesrecht",
    "BP_FirstRichtungsLinie", "BP_GemeinschaftsanlagenZuordnung", "BP_HoehenMass",
    "BP_Immissionsschutz", "BP_RegelungVergnuegungsstaetten", "BP_SchutzPflegeEntwicklungsMassnahme",
    "BP_SpezielleBauweise", "BP_UnverbindlicheVormerkung", "BP_Veraenderungssperre",
    "BP_Wegerecht", "BP_AbweichungVonBaugrenze", "BP_AbweichungVonUeberbaubererGrundstuecksFlaeche",
    "BP_AbweichungVonUeberbaubarerGrundstuecksFlaeche", "BP_RichtungssektorGrenze", "BP_ZusatzkontingentLaerm",
    "BP_ZusatzkontingentLaermFlaeche", "BP_Sichtflaeche", "BP_Symbole",
    "BP_Beschriftung", "BP_RekultivierungsFlaeche", "BP_TextlicheFestsetzungsFlaeche",
    "BP_TextAbschnittFlaeche", "BP_ZentralerVersorgungsbereich", "LP_Plan",
    "LP_Bereich", "LP_AllgGruenflaeche", "LP_Biotopverbundflaeche",
    "LP_TextlicheFestsetzungsFlaeche", "LP_ZuBegruenendeGrundstueckflaeche", "XP_Bereich",
    "BP_Dachgestaltung", "BP_EmissionskontingentLaerm", "BP_EmissionskontingentLaermGebiet",
    "BP_Flaechenobjekt", "BP_Flaechenschlussobjekt", "BP_FlaecheOhneFestsetzung",
    "BP_Geometrieobjekt", "BP_Linienobjekt", "BP_Objekt",
    "BP_Punktobjekt", "BP_Richtungssektor", "BP_Ueberlagerungsobjekt",
    "LP_Abgrenzung", "LP_AnpflanzungBindungErhaltung", "LP_Ausgleich",
    "LP_Bodenschutzrecht", "LP_ErholungFreizeit", "LP_Flaechenobjekt",
    "LP_Forstrecht", "LP_GenerischesObjekt", "LP_Geometrieobjekt",
    "LP_Landschaftsbild", "LP_Linienobjekt", "LP_NutzungsAusschluss",
    "LP_NutzungserfordernisRegelung", "LP_Objekt", "LP_PlanerischeVertiefung",
    "LP_Punktobjekt", "LP_SchutzobjektInternatRecht", "LP_SchutzobjektLandesrecht",
    "LP_SchutzPflegeEntwicklung", "LP_SonstigesRecht", "LP_WasserrechtGemeingebrEinschraenkungNaturschutz",
    "LP_WasserrechtSchutzgebiet", "LP_WasserrechtSonstige", "LP_WasserrechtWirtschaftAbflussHochwSchutz",
    "LP_Zwischennutzung", "LP_ReferenzLPObjekt", "LP_VorschlagIntegrationBauleitplanung",
    "LP_VorschlagIntegrationRaumordnung", "LP_SchutzBestimmterTeileVonNaturUndLandschaft", "LP_BiotopverbundBiotopvernetzung",
    "LP_Eingriffsregelung", "LP_ZieleErfordernisseMassnahmen", "LP_TextAbschnittObjekt",
    "SO_Schienenverkehrsrecht", "SO_Gewaesser", "BP_KennzeichnungsFlaeche",
    "SO_Wasserrecht", "SO_Forstrecht", "SO_Bodenschutzrecht",
    "SO_Denkmalschutzrecht", "SO_Baubeschraenkung", "SO_Wasserwirtschaft",
    "SO_Sichtflaeche", "SO_TextAbschnittFlaeche", "SO_Gelaendemorphologie",
    "SO_SchutzgebietWasserrecht", "SO_Luftverkehrsrecht", "SO_SchutzgebietSonstigesRecht",
    "FP_Aufschuettung", "FP_Wasserwirtschaft", "FP_NutzungsbeschraenkungsFlaeche",
    "FP_Nutzungsbeschraenkung", "FP_Abgrabung", "FP_SchutzPflegeEntwicklung",
    "FP_UnverbindlicheVormerkung", "FP_PrivilegiertesVorhaben", "SO_Strassenverkehrsrecht",
    "SO_Bauverbotszone", "SO_Grenze", "SO_Flaechenobjekt",
    "SO_Gebiet", "SO_Geometrieobjekt", "SO_Linienobjekt",
    "SO_Objekt", "SO_Punktobjekt", "SO_SchutzgebietNaturschutzrecht",
    "SO_SonstigesRecht", "XP_AbstraktesPraesentationsobjekt", "XP_BegruendungAbschnitt",
    "XP_DatumAttribut", "XP_DoubleAttribut", "XP_ExterneReferenz",
    "XP_FPO", "XP_Gemeinde", "XP_GenerAttribut",
    "XP_Hoehenangabe", "XP_IntegerAttribut", "XP_LPO",
    "XP_LTO", "XP_Nutzungsschablone", "XP_Objekt",
    "XP_Plan", "XP_Plangeber", "XP_Flaechengeometrie",
    "XP_Praesentationsobjekt", "XP_SPEMassnahmenDaten", "XP_SpezExterneReferenz",
    "XP_StringAttribut", "XP_TPO", "XP_URLAttribut",
    "XP_VerbundenerPlan", "XP_VerfahrensMerkmal", "XP_WirksamkeitBedingung",
    "BP_StrassenbegrenzungsLinie", "BP_NutzungsartenGrenze", "BP_EinfahrtsbereichLinie",
    "BP_BauGrenze", "BP_BauLinie", "BP_GebaeudeStellung",
    "XP_Liniengeometrie", "XP_Punktgeometrie", "XP_PPO",
    "XP_PTO", "XP_RasterplanBasis", "XP_Rasterdarstellung",
    "XP_TextAbschnitt", "SO_TextAbschnitt", "RP_TextAbschnitt",
    "LP_TextAbschnitt", "FP_TextAbschnitt", "BP_TextAbschnitt",
)


def _qml_ebenen_sortiert(ebenen):
    """Ebenen (Name, Typ, SRID) in Reader-Reihenfolge, Unbekannte am Ende.

    Stabile Sortierung: gleiche Schluessel (zwei Unbekannte) behalten ihre
    bisherige Reihenfolge.
    """
    position = {name: i for i, name in enumerate(QML_EBENEN_REIHENFOLGE)}
    return sorted(ebenen,
                  key=lambda ebene: position.get(ebene[0],
                                                len(QML_EBENEN_REIHENFOLGE)))


def _mapfile_stil_qml(plan, ows_uri, kontext):
    """Zeichenvorschrift aus den QGIS-QML des xplan-reader (Stil "qml").

    Der Stil zeichnet, was QGIS-Nutzende aus dem Reader kennen — inklusive der
    Planzeichen, die weder das SLD noch die SE-Vorlagen hergeben. Zwei Dinge
    muss der Baumeister dabei leisten, die der "mapfile"-Stil nicht kennt:

    1) ``SIZEUNITS`` gilt je Ebene, nicht je STYLE (gemessen: loadStyle():
       Unknown identifier). Die QML mischen aber Millimeter und Kartenmasse,
       deshalb entstehen aus einer Tabelle bis zu drei Ebenen; die zweite
       traegt das Suffix ``_m``, die Schraffur-Ebene (Maszeinheit ``FALSE``,
       Pixel) das Suffix ``_p``. Auf ihr darf die ``SIZEUNITS``-Zeile gar
       nicht stehen — nur dann zeichnet MapServer 8.4 ``TYPE HATCH``
       (gemessen: mit ``INCHES``/``TRUE`` laeuft der Renderer bei kleinen
       Werten endlos, mit ausdruecklichem ``FALSE`` bleibt die Zeichnung
       leer; Sonden /tmp/opencode/klassenfang/sonde_kalib*.py).
    2) Objektarten ohne QML-Vorlage fallen nicht weg, sondern zeichnen in der
       Grunddarstellung (Datei ``_grund.map`` des Konverters).
    3) MapServer malt Ebenen in Dokumentreihenfolge (spaetere oben), QGIS von
       unten nach oben — die Reihenfolge der LAYER-Blöcke richtet sich daher
       nach der Layerliste des xplan-reader (``QML_EBENEN_REIHENFOLGE``),
       nicht nach der GML-Reihenfolge."""
    import copy

    import mappyfile
    map, layer_vorlage, ebenen, quell_pfad, extent = kontext
    map["symbolset"] = QML_SYMBOLSET_PFAD
    felder_pro_ebene = felder_aus_quelle(quell_pfad)
    stil_text = _fragment("style_unsichtbar_vollvektoriell.map")
    grund_klassen = _klassen_datei(QML_GRUND_DATEI, QML_KLASSEN_DIR, "qml")
    layer_texte = []
    for ebenenname, typ, srid in _qml_ebenen_sortiert(ebenen):
        felder = {f.lower() for f in felder_pro_ebene.get(ebenenname, ())}
        klassen = _klassen_datei(ebenenname, QML_KLASSEN_DIR, "qml")
        if not klassen:
            # Keine Vorlage von xplan-reader — die Grunddarstellung verhindert,
            # dass die Objektart in diesem Stil ganz fehlt.
            klassen = grund_klassen
        label_text = (_fragment("label_aufschrift_vollvektoriell.map")
                      if "aufschrift" in felder else "")
        gruppen = {"INCHES": [], "METERS": []}
        verworfen = 0

        def einlegen(klassenliste):
            """CLASS-Texte einer Vorlagendatei in die Einheitsgruppen sortieren."""
            nonlocal verworfen
            for meta, text in klassenliste:
                if not _klasse_zur_ebene(meta, typ, felder, "qml"):
                    continue
                zulaessig = _klasse_zulaessig_qml(text, quell_pfad, ebenenname)
                if zulaessig is None:
                    verworfen += 1
                    continue
                einheit = meta.get("qml_sizeunits", "INCHES")
                gruppen.setdefault(einheit, []).append(
                    _klasse_vervollstaendigen(zulaessig, label_text, stil_text))

        einlegen(klassen)
        if not any(gruppen.values()) and klassen is not grund_klassen:
            # Alle Regeln dieser Objektart sind zur Laufzeit entfallen — die
            # Ebene nicht streichen (ein Plan, der die Objektart fuehrt, waere
            # im Dienst unsichtbar), sondern in der Grunddarstellung zeichnen.
            einlegen(grund_klassen)
        if verworfen:
            logger.info("%s: %d QML-Regel(n) mit von MapServer 8.4 nicht "
                        "parbarem Ausdruck entfallen", ebenenname, verworfen)
        # Die Einheit mit den meisten Regeln bekommt den ebenenreinen Namen,
        # damit GetCapabilities die vertraute Objektart nennt. Die
        # Schraffur-Ebene (FALSE = Pixel ohne SIZEUNITS-Zeile) zeichnet immer
        # zuletzt — als Muster gehort sie uber die Flachenfuellungen.
        geordnet = sorted(gruppen.items(), key=lambda kv: (kv[0] == "FALSE",
                                                            -len(kv[1])))
        for lauf, (einheit, klassen_texte) in enumerate(geordnet):
            if not klassen_texte:
                continue
            layer = copy.deepcopy(layer_vorlage)
            layer.pop("styleitem", None)
            anhang = {"METERS": "_m", "FALSE": "_p"}.get(einheit, "_x")
            layer["name"] = ebenenname if lauf == 0 else ebenenname + anhang
            layer["type"] = typ
            layer["connection"] = quell_pfad
            layer["data"] = ebenenname
            layer["projection"] = ["init=epsg:%d" % srid]
            if einheit == "FALSE":
                # Schraffur-Ebene ohne SIZEUNITS-Zeile — siehe Docstring.
                layer.pop("sizeunits", None)
            else:
                layer["sizeunits"] = einheit
            layer["metadata"]["wms_title"] = (
                ebenenname if lauf == 0
                else "%s%s" % (ebenenname, {"METERS": " (Kartenmasse)",
                                            "FALSE": " (Pixelmasse)"
                                            }.get(einheit, "")))
            layer["metadata"]["wms_extent"] = _extent_in_projektion(
                extent, srid)
            layer_texte.append(_layer_text(mappyfile, layer, klassen_texte))
    if not layer_texte:
        return None
    return _setze_bloeche(mappyfile.dumps(map), layer_texte)


def _mapfile_stil_qmlsld(plan, ows_uri, kontext):
    """Zeichenvorschrift aus dem QGIS-eigenen SLD-Export der QML (Stil "qmlsld").

    QGIS malt mit seinen QML selbst am genauesten — dieser Stil haelt fest,
    was QGIS' eigener SLD-Export daraus macht (mapserver/qml_sld/), und
    erspart damit dem Hand-Uebersetzer des "qml"-Stils die Details, die ihm
    entgehen. Gemessen am Beispielplan Alt-Hamborn gegen das von QGIS mit
    denselben QML gerenderte Referenzbild (1000x600 ueber dem vollen
    Geltungsbereich): 56,8 % exakte Pixel bei mittlerer Farbdistanz 96,1,
    der Hand-Konverter 42,1 % bei 123,7 — der Ausschlag kommt von Schraffuren
    und verschachtelten Symbolizern, die er zu deckenden Vollflaechen macht
    (BP_Bereich uebergoss dort die ganze Karte grau: 82 535 Pixel einer
    Farbe, die QGIS nie malt).

    Gegenueber dem "sld"-Stil sind zwei Laufzeit-Schutze noetig, beide
    gemessen an MapServer 8.4 und beide in qmlsld_fuer_mapfile begruendet:
    Regeln auf fehlende Spalten entlassen sonst die ganze Ebene, und die
    relativ referenzierten SVG-Planzeichen brauchen absolute Pfade. Das
    zugehoerige VALIDATION-Muster laesst gezielt nur die eingecheckten
    Dateien des Planzeichen-Ordners durch — SLD kommen in diesem Stil
    ausschliesslich aus dem Repo, niemals aus einem Nutzerrequest
    (SLD/SLD_BODY wirft die View vorher aus). Objektarten, fuer die der
    Export keine SLD fuehrt (leere Stile wie BP_GemeinschaftsanlagenZuordnung),
    erscheinen nicht — der Dienst publiziert nur, was er zeichnen kann; die
    Grunddarstellung des "qml"-Stils ist hier bewusst nicht nachgebaut."""
    import copy

    import mappyfile
    map, layer_vorlage, ebenen, quell_pfad, extent = kontext
    felder_pro_ebene = felder_aus_quelle(quell_pfad)
    # Das VALIDATION-Muster prueft den rohen xlink:href-Wert und muss im
    # WEB-Block des MAP stehen (ein Layer-VALIDATION wird dafuer nicht
    # gelesen, gemessen 8.4). Anker ist der eingecheckte Planzeichen-Ordner.
    map["web"]["validation"]["sld_external_graphic"] = (
        r"^%s/symbole/[A-Za-z0-9_.\-/]+\.svg$" % re.escape(QML_SLD_DIR))
    for ebenenname, typ, srid in ebenen:
        sld_pfad = qmlsld_datei_fuer(ebenenname, typ)
        if sld_pfad is None:
            logger.info("%s: keine QGIS-SLD-Datei, Ebene wird nicht "
                        "publiziert", ebenenname)
            continue
        felder = {f.lower() for f in felder_pro_ebene.get(ebenenname, ())}
        kopie = qmlsld_fuer_mapfile(sld_pfad, ebenenname, felder)
        with open(kopie, encoding="utf-8") as datei:
            if "<Rule>" not in datei.read():
                # Alle Regeln entfallen (nur die des "qml"-Stils bekannte
                # Ursache: fehlende Spalten) — eine Ebene ohne jede Regel
                # zeichnet nichts und waere nur Ballast in GetCapabilities.
                logger.info("%s: alle Regeln der QGIS-SLD entfallen, Ebene "
                            "wird nicht publiziert", ebenenname)
                continue
        layer = copy.deepcopy(layer_vorlage)
        layer["name"] = ebenenname
        layer["type"] = typ
        layer["connection"] = quell_pfad
        layer["data"] = ebenenname
        layer["styleitem"] = "sld://" + kopie
        layer["projection"] = ["init=epsg:%d" % srid]
        layer["metadata"]["wms_title"] = ebenenname
        # Geltungsbereich des Plans als Layer-Extent — Clients zoomen damit
        # den Plan aus, nicht einzelne Objektarten
        layer["metadata"]["wms_extent"] = _extent_in_projektion(extent, srid)
        map["layers"].append(layer)
    if not map["layers"]:
        return None
    return mappyfile.dumps(map)


# Die umgesetzten Stile des Plan-OWS. Neue Zeichenvorschriften (z. B. QML aus
# QGIS-Projekten) tragen sich hier ein und werden ueber die Einstellung
# XPLANUNG_LIGHT_CONFIG['plan_ows_styles'] angeboten.
STIL_ERZEUGER = {
    "sld": _mapfile_stil_sld,
    "mapfile": _mapfile_stil_se_klassen,
    "qml": _mapfile_stil_qml,
    "qmlsld": _mapfile_stil_qmlsld,
}


def plan_ows_stile():
    """Die Stile, die der Plan-OWS ausliefert.

    Die Einstellung XPLANUNG_LIGHT_CONFIG['plan_ows_styles'] nennt die
    gewuenschten Stile; uebrig bleiben die umgesetzten (Schluessel von
    STIL_ERZEUGER) in der eingestellten Reihenfolge. Der erste Eintrag
    bedient die Route ohne Stilangabe.

    Fehlte der Schluessel ganz, liefert die Funktion alle umgesetzten Stile:
    vor der Stil-Auswahl brauchte der Plan-OWS ihn nicht, und eine
    Produktionsdatei, die das Woerterbuch ersetzt statt einen Einzelwert
    hineinzuschreiben (oder ein Test mit override_settings) kennt ihn nicht.
    Ein optionaler Schluessel darf keinen Dienst abschalten — gemessen als
    Produktionsausfall aller Plaene. Ausdruecklich [] ist dagegen eine
    Entscheidung: dann wird kein Stil angeboten und die Route antwortet 404."""
    erlaubt = settings.XPLANUNG_LIGHT_CONFIG.get("plan_ows_styles")
    if erlaubt is None:
        return list(STIL_ERZEUGER)
    return [stil for stil in erlaubt if stil in STIL_ERZEUGER]


def standard_stil():
    """Der Stil der Route ohne Stilangabe, None wenn keiner umgesetzt ist."""
    stile = plan_ows_stile()
    return stile[0] if stile else None


def generate_mapfile_plan(plan, ows_uri, stil=None):
    """Mapfile-String fuer den vollvektoriellen Plan-OWS im gewuenschten Stil.

    stil=None waehlt den ersten der angebotenen Stile (siehe plan_ows_stile).
    Liefert None zurueck, wenn der Stil nicht umgesetzt ist oder das GML des
    Plans keine renderbare Ebene enthaelt — der View antwortet dann mit 404,
    statt einen leeren Dienst zu publizieren.
    """
    import copy

    if stil is None:
        stil = standard_stil()
    erzeuge = STIL_ERZEUGER.get(stil)
    if erzeuge is None:
        return None
    datei = gml_datei_fuer_plan(plan)
    if datei is None:
        return None
    gml_pfad, stempel = datei
    # Wenn moeglich aus der GeoPackage-Zwischenablage zeichnen (R-Raumindex,
    # gemessen ~100x schneller als das GML bei realistischen Dateigroessen);
    # sonst direkt aus dem GML.
    quell_pfad = gpkg_fuer_datei(gml_pfad) or gml_pfad
    ebenen = ebenen_aus_gml(quell_pfad)
    if not ebenen:
        return None
    extent = _extent_text(plan)
    if extent is None:
        return None

    map, layer_vorlage = _vorlagen_laden()

    map = copy.deepcopy(map)
    map["extent"] = extent
    # Schriftnamen aus dem SLD ("arial") schlagen in der mitgelieferten
    # fonts.list nach — ohne FONTSET fiele MapServer auf die eingebaute
    # Vektorschrift zurueck
    map["fontset"] = FONTS_LIST
    map["web"]["metadata"]["ows_name"] = "PlanOWS.%s" % plan.pk
    map["web"]["metadata"]["ows_title"] = "Vollvektorieller Plan: %s" % plan.name
    map["web"]["metadata"]["ows_onlineresource"] = ows_uri
    map["web"]["metadata"]["ows_extent"] = extent
    gemeinden = ", ".join(str(g) for g in plan.gemeinde.all()[:3])
    map["web"]["metadata"]["ows_contactorganization"] = gemeinden

    map["layers"] = []
    return erzeuge(plan, ows_uri,
                   (map, layer_vorlage, ebenen, quell_pfad, extent))
