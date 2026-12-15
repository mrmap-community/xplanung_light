# -*- coding: utf-8 -*-
"""Helfer fuer den vollvektoriellen Plan-OWS.

Ein Plan gilt als vollvektoriell, wenn ein oeffentlicher GML-Anhang existiert
und dieser per GDAL Objektarten mit Geometrie und Features enthaelt, fuer die
das mitgelieferte SLD eine Zeichenvorschrift hat (NamedLayer). Was nicht
gerendert werden kann, erscheint nicht als Layer — der Dienst publiziert nur,
was er zeichnet.
"""
import hashlib
import os
import re
import shutil
import subprocess
from xml.etree import ElementTree as ET

from django.conf import settings
from django.contrib.gis.gdal import DataSource
from django.core.cache import cache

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


def gml_anhang_fuer_plan(plan):
    """Neuester oeffentlicher GML-Anhang des Plans, sonst None.

    Mehrere GML-Anhaenge (Nachlieferung): der neueste public-Anhang gewinnt.
    GenericMetadata fuehrt kein Zeitstempel-Feld, also entscheidet die id.
    Defensiv gegen Attrappen ohne attachments-Beziehung (Detailseiten-Tests
    arbeiten mit SimpleNamespace-Plaenen).
    """
    attachments = getattr(plan, "attachments", None)
    if attachments is None:
        return None
    for anhang in attachments.filter(public=True).order_by("-id"):
        name = anhang.attachment.name or ""
        if name.lower().endswith(".gml"):
            if anhang.attachment.storage.exists(name):
                return anhang
    return None


def anhangs_stempel(anhang):
    """Aenderungsstand eines Anhangs fuer den Mapfile-Cache-Schluessel:
    generic_id plus Dateiaenderungszeit (ein Ueberschreiben entwertet den
    Cache, ohne dass ein Zeitstempel-Feld noetig waere)."""
    try:
        geaendert = anhang.attachment.storage.get_modified_time(
            anhang.attachment.name)
        return "%s_%s" % (anhang.generic_id, int(geaendert.timestamp()))
    except Exception:
        return str(anhang.generic_id)


# Umwandlung nach GeoPackage: gemessen an einem realistischen XPlanGML
# (18 MB, 9850 Features, 19 Objektarten) zeichnet MapServer aus dem GML
# 1,8 s pro GetMap — jedes OGR-Layer parst das XML bei jeder Anfrage neu.
# Aus dem GeoPackage mit R-Raumindex zeichnet dasselbe Mapfile in 0,018 s,
# die Umwandlung kostet einmal 3 s. Sie wird pro Anhangs-Stempel vorgehalten
# (MEDIA_ROOT/ows_vektorcache), ein neuer Upload erzeugt eine neue Datei.
GPKG_VERZEICHNIS = "ows_vektorcache"
GPKG_UMWANDLUNGS_TIMEOUT = 120  # Sekunden


def gpkg_fuer_anhang(anhang):
    """Pfad einer GeoPackage-Zwischenablage des GML-Anhangs, sonst None.

    Die Datei bleibt liegen, bis der Anhang sich aendert (Stempel im Namen);
    alte Stempel derselben Quelle werden geloescht. Scheitert die Umwandlung
    (kein ogr2ogr, Zeitlimit, defektes GML), liefert None zurueck und der
    Aufrufer zeichnet direkt aus dem GML — der Dienst bleibt in jedem Fall
    benutzbar.
    """
    quelle = os.path.abspath(anhang.attachment.path)
    if not os.path.exists(quelle):
        return None
    ogr2ogr = shutil.which("ogr2ogr")
    if ogr2ogr is None:
        return None
    kuerzel = hashlib.md5(quelle.encode("utf-8")).hexdigest()[:16]
    stempel_hash = hashlib.md5(
        anhangs_stempel(anhang).encode("utf-8")).hexdigest()[:12]
    verzeichnis = os.path.join(str(settings.MEDIA_ROOT), GPKG_VERZEICHNIS)
    dateiname = "%s_%s.gpkg" % (kuerzel, stempel_hash)
    ziel = os.path.join(verzeichnis, dateiname)
    if os.path.exists(ziel):
        return ziel
    try:
        os.makedirs(verzeichnis, exist_ok=True)
        for alt in os.listdir(verzeichnis):
            if (alt.startswith(kuerzel + "_") and alt.endswith(".gpkg")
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
        geometrie_typ = ebene.geom_type.name if ebene.geom_type else None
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
    oeffentlicher Plan, oeffentlicher GML-Anhang, mindestens eine renderbare
    Objektart. Das Ergebnis wird kurz gecacht, damit die Plan-Detailseite
    nicht bei jedem Aufruf das GML oeffnet. Defensiv gegen Attrappen ohne
    oeffentlichkeits-Feld: ohne Nachweis kein Link."""
    if not getattr(plan, "public", False):
        return False
    anhang = gml_anhang_fuer_plan(plan)
    if anhang is None:
        return False
    schluessel = "plan_ows_verfuegbar_%s_%s" % (plan.pk, anhangs_stempel(anhang))
    wert = cache.get(schluessel)
    if wert is None:
        wert = bool(ebenen_aus_gml(
            gpkg_fuer_anhang(anhang) or anhang.attachment.path))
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


def generate_mapfile_plan(plan, anhang, ows_uri):
    """Mapfile-String fuer den vollvektoriellen Plan-OWS.

    Liefert None zurueck, wenn das GML keine renderbare Ebene enthaelt —
    der View antwortet dann mit 404, statt einen leeren Dienst zu publizieren.
    """
    import copy

    import mappyfile
    # Wenn moeglich aus der GeoPackage-Zwischenablage zeichnen (R-Raumindex,
    # gemessen ~100x schneller als das GML bei realistischen Dateigroessen);
    # sonst direkt aus dem GML.
    quell_pfad = gpkg_fuer_anhang(anhang) or anhang.attachment.path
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
