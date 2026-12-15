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
import hashlib
import logging
import os
import re
import shutil
import subprocess
from xml.etree import ElementTree as ET

from django.conf import settings
from django.contrib.gis.gdal import DataSource
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Geometrietyp-Namen aus GDAL auf MapServer-TYPE abgebildet
TYP_KARTE = {"Polygon": "POLYGON", "LineString": "LINE", "Point": "POINT"}

SLD_PFAD = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/sld/xplanung.sld"))
TEMPLAT_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "../mapserver/mapfile_templates"))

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
    """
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
        try:
            geometrie_typ = ebene.geom_type.name if ebene.geom_type else None
        except Exception:
            # Layer ohne Geometriespalte (z. B. eine GPKG-Tabelle ohne
            # Geometrie, die ogr2ogr aus einem Attribut-Objekttyp erzeugt) —
            # GDAL wirft fuer sie "Invalid OGR Integer Type"; zeichnen
            # laesst sich daraus nichts, also weiter zur naechsten Ebene.
            continue
        # XPlanGML fuehrt oft eine Tiefenachse mit (srsDimension="3"); GDAL
        # meldet dann Polygon25D/LineString25D/Point25D. MapServer ignoriert
        # Z — die Achse darf die Ebene nicht ausfiltern (Importe streichen
        # sie vor dem Speichern, rohe GML-Anhaenge nicht).
        for _ in range(2):  # maximal zwei Endungen (z. B. "ZM")
            for endung in ("25D", "3D", "ZM", "M", "Z"):
                if geometrie_typ and geometrie_typ.endswith(endung):
                    geometrie_typ = geometrie_typ[:-len(endung)]
                    break
        typ = TYP_KARTE.get(geometrie_typ)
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


def ows_verfuegbar_fuer_plan(plan):
    """True, wenn der vollvektorielle Plan-OWS diesen Plan zeichnen kann:
    oeffentlicher Plan, GML im Modell, mindestens eine renderbare
    Objektart. Das Ergebnis wird kurz gecacht, damit die Plan-Detailseite
    nicht bei jedem Aufruf das GML oeffnet. Defensiv gegen Attrappen ohne
    oeffentlichkeits-Feld: ohne Nachweis kein Link."""
    if not getattr(plan, "public", False):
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


def generate_mapfile_plan(plan, ows_uri):
    """Mapfile-String fuer den vollvektoriellen Plan-OWS.

    Liefert None zurueck, wenn das GML des Plans keine renderbare Ebene
    enthaelt — der View antwortet dann mit 404, statt einen leeren Dienst
    zu publizieren.
    """
    import copy

    import mappyfile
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
    map["web"]["metadata"]["ows_name"] = "PlanOWS.%s" % plan.pk
    map["web"]["metadata"]["ows_title"] = "Vollvektorieller Plan: %s" % plan.name
    map["web"]["metadata"]["ows_onlineresource"] = ows_uri
    map["web"]["metadata"]["ows_extent"] = extent
    gemeinden = ", ".join(str(g) for g in plan.gemeinde.all()[:3])
    map["web"]["metadata"]["ows_contactorganization"] = gemeinden

    map["layers"] = []
    for ebenenname, typ, srid in ebenen:
        # copy.deepcopy statt mappyfile.loads(mappyfile.dumps(...)):
        # jedes loads parse den Template-Text neu (gemessen 0,19 s je Layer,
        # 18 Layer = 3,4 s pro Mapfile). Der Deepcopy der eingelesenen Vorlage
        # kostet 0,001 s und liefert denselben dict-Zustand.
        layer = copy.deepcopy(layer_vorlage)
        layer["name"] = ebenenname
        layer["type"] = typ
        layer["connection"] = quell_pfad
        layer["data"] = ebenenname
        layer["styleitem"] = "sld://" + SLD_PFAD
        layer["projection"] = ["init=epsg:%d" % srid]
        layer["metadata"]["wms_title"] = ebenenname
        layer["metadata"]["wms_extent"] = extent
        map["layers"].append(layer)

    return mappyfile.dumps(map)
