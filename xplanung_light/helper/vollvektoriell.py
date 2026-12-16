# -*- coding: utf-8 -*-
"""Helfer fuer den vollvektoriellen Plan-OWS.

Quelle ist das am Plan gespeicherte XPlanung-GML (`XPlan.xplan_gml`),
aufgefrischt um die aktuellen Datenbank-Attribute — exakt das Dokument, das
auch die Proxy-Route `/bplan/<pk>/xplan/` ausliefert. Damit gilt fuer den
Vektordienst dieselbe Objektberechtigung wie fuer den Plan selbst (public +
Wirksamkeit), und Attributaenderungen des Verwalters sind sofort gezeichnet.
Ein Plan gilt als vollvektoriell, wenn sein GML per GDAL Objektarten mit
Geometrie und Features enthaelt, fuer die das mitgelieferte SLD eine
Zeichenvorschrift hat (NamedLayer). Was nicht gerendert werden kann,
erscheint nicht als Layer — der Dienst publiziert nur, was er zeichnet.
"""
import datetime
import hashlib
import logging
import os
import re
import shutil
import sqlite3
import subprocess
from xml.etree import ElementTree as ET

from django.conf import settings
from django.contrib.gis.gdal import DataSource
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
        # In eine temporaere Datei und umziehen: zwei Worker, die denselben
        # Anhang gleichzeitig umwandeln, schreiben sich nicht ins Gelege.
        temporar = "%s.tmp%d" % (ziel, os.getpid())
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


def plan_wirksam(plan):
    """Sichtbarkeitsregel des Plan-OWS: nur wirksame Plaene zeichnen.

    BPlans fuehren das Datum des Inkrafttretens (inkrafttretens_datum),
    FPlans das der Wirksamkeit (wirksamkeits_datum). Der Import uebernimmt
    beide aus dem GML (xplan:inkrafttretensDatum bzw.
    xplan:wirksamkeitsDatum); Plaene ohne Datum bleiben unsichtbar, bis
    die Verwaltung es nachtraegt.
    """
    feld = ("wirksamkeits_datum" if type(plan).__name__ == "FPlan"
            else "inkrafttretens_datum")
    datum = getattr(plan, feld, None)
    return bool(datum and datum <= datetime.date.today())


def ows_verfuegbar_fuer_plan(plan):
    """True, wenn der vollvektorielle Plan-OWS diesen Plan zeichnen kann:
    oeffentlicher und wirksamer Plan, GML im Modell, mindestens eine
    renderbare Objektart. Das Ergebnis wird kurz gecacht, damit die Plan-Detailseite
    nicht bei jedem Aufruf das GML oeffnet. Defensiv gegen Attrappen ohne
    oeffentlichkeits-Feld: ohne Nachweis kein Link. Die Wirksamkeitspruefung
    muss hier stehen, sonst verlinkt die Detailseite auf einen Dienst, der
    in views/vollvektoriell.py mit 404 antwortet (gemessen am Beispiel
    Alt-Hamborn: Plan ohne inkrafttretens_datum)."""
    if not getattr(plan, "public", False):
        return False
    if not plan_ows_stile():
        # Ohne angebotene Zeichenvorschrift antwortet die Route 404 ("Kein
        # Stil eingerichtet") — die Detailseite darf nicht auf einen Dienst
        # verlinken, den es beim Klick nicht gibt. Derselbe Alt-Hamborn-
        # Fehler wie beim fehlenden Datum, hier ueber die Zeichenvorschrift.
        return False
    if not plan_wirksam(plan):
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
    stempel = tuple(os.path.getmtime(os.path.join(TEMPLAT_DIR, d)) for d in dateien)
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


def _klassen_datei(objektart):
    """[(Metadaten, CLASS-Text)] der Objektart; [] wenn es keine Datei gibt.

    Puffer pro Prozess (Schluessel: Aenderungszeit der Datei) — die Dateien
    sind erzeugt und aendern sich nur bei Katalog-Aktualisierungen."""
    if not objektart or any(t in objektart for t in ("/", "\\", "..", "\x00")):
        return []          # Ebenennamen kommen aus dem GML — kein Pfad sein
    pfad = os.path.join(SE_KLASSEN_DIR, "%s.map" % objektart)
    try:
        stempel = os.path.getmtime(pfad)
    except OSError:
        return []
    gepuffert = _KLASSEN_PUFFER.get(objektart)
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
            klassen.append((dict(re.findall(r'"(se_[a-z_]+)" "([^"]*)"', text)),
                            text))
            laufend = None
    _KLASSEN_PUFFER[objektart] = (stempel, klassen)
    return klassen


def _klasse_zur_ebene(meta, typ, felder):
    """True, wenn die Regel zur Ebene passt (Geometrie und Filterfelder).

    Zwei Gruesnde zum Verwerfen: die SE-Vorlage verlangt eine andere
    Geometrie, als die Ebene liefert (dieselbe Objektart kann in einem Plan
    flaechig und in einem anderen linienhaft vorkommen), und die Regel
    filtert auf ein Attribut, das die Daten nicht fuehren. MapServer lehnt
    nicht etwa nur die Regel ab — eine Expression auf ein fehlendes Feld
    entlaesst den kompletten Layer ("Invalid Field name", gemessen
    MapServer 8.4), und eine Regel fuer die falsche Geometrie zeichnet
    Planzeichen ins Leere."""
    geometrie = meta.get("se_geometrie", "A")
    if "A" not in geometrie:
        erwartet = GEOMETRIE_BUCHSTABE.get(typ)
        if erwartet is None or erwartet not in geometrie:
            return False
    for feld in (meta.get("se_felder") or "").split(","):
        if feld and feld.lower() not in felder:
            return False
    return True


# ---------------------------------------------------------------------------
# Was MapServer 8.4 in CLASS EXPRESSION tatsaechlich parst
#
# Gemessen am vom Generator erzeugten Mapfile von Plan 69 (Ebene XP_PPO, 46
# Punkte), gezaehlt ueber die PNG-Groesse; Eichpunkte: 1582 B = kein Feature,
# 10630 B = alle 46. Erlaubt sind =, !=, AND, OR, NOT und "in" mit GENAU EINEM
# Wert ("in (\"a\",\"b\")" wird abgelehnt); Feldverweise muessen in
# Anfuehrungszeichen stehen. Abgelehnt wird — und zwar nicht etwa nur die
# Regel, sondern mit "msEvalExpression: Expression parser error" die ganze
# Ebene, die Anfrage endet bei 0 Bytes Bild:
#     like in jeder Form, =~, IS NULL, BETWEEN, [feld] ohne Anfuehrungszeichen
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
# zitierten Textwerte entfernt sind, damit "= \"a like b\"" nicht taeuscht
_UNPARBAR = re.compile(r"(?i)\b(?:like|between)\b|=~|\bis\s+null\b")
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
    ohne_werte = _ZITAT.sub("''", ausdruck)
    if _UNPARBAR.search(ohne_werte) or _UNZITIERTES_FELD.search(ohne_werte):
        return None
    return (text[:treffer.start()] + einrueckung + "EXPRESSION " + ausdruck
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
        layer["metadata"]["wms_extent"] = extent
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
            if not _klasse_zur_ebene(meta, typ, felder):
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
        layer["metadata"]["wms_extent"] = extent
        if meter:
            # die SE-Maesse sind Meter (Druckmasstab) — ohne diese Angabe
            # laege MapServer 2,8 auf einen Pixel und die Planzeichen
            # verschwinden (gemessen MapServer 8.4)
            layer["sizeunits"] = "METERS"
        layer_texte.append(_layer_text(mappyfile, layer, klassen_texte))
    if not layer_texte:
        return None
    return _setze_bloeche(mappyfile.dumps(map), layer_texte)


# Die umgesetzten Stile des Plan-OWS. Neue Zeichenvorschriften (z. B. QML aus
# QGIS-Projekten) tragen sich hier ein und werden ueber die Einstellung
# XPLANUNG_LIGHT_CONFIG['plan_ows_styles'] angeboten.
STIL_ERZEUGER = {
    "sld": _mapfile_stil_sld,
    "mapfile": _mapfile_stil_se_klassen,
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
