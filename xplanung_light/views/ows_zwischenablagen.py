# -*- coding: utf-8 -*-
"""Admin-Oberfläche für die OWS-Zwischenablagen unter MEDIA_ROOT.

Der vollvektorielle Plan-OWS legt drei Zwischenablagen unter MEDIA_ROOT an:
``ows_gmlcache`` (das aus dem Modell erzeugte Plan-GML), ``ows_vektorcache``
(die GeoPackage-Umwandlung davon) und ``ows_sldcache`` (die je Plan
zusammengefasste SLD). Sie wachsen mit jedem Plan und jeder Attributänderung;
geräumt wird bisher nur der Altbestand desselben Plans, nie der anderer Pläne.
Diese Oberfläche zeigt das Volumen und löscht auf Knopfdruck. Die regelmäßige
Automatik (cron oder django-q) ist bewusst nicht Teil dieses Zweigs.

Ein eigenes Modell gibt es hier nicht: die Oberfläche beschreibt
Dateisystemzustand, keinen Bankinhalt. Ein Modell mit ``managed = False`` hätte
einen Migrationspunkt für eine tabellose „Tabelle" erzeugt und den
Migrationswächter beschäftigt, ohne etwas zu prüfen.
"""
import datetime
import logging
import os
import re

from django.contrib import admin, messages
from django.conf import settings
from django.shortcuts import render

from xplanung_light.helper.vollvektoriell import (
    GML_VERZEICHNIS, GPKG_VERZEICHNIS, SLD_VERZEICHNIS)

logger = logging.getLogger(__name__)

# Die bekannten Zwischenablagen — aus dem Helfer geholt, damit eine neue
# Zwischenablage dort hier nicht übersehen werden kann. Bewusst keine
# beliebige ows*-Maske: gelöscht wird nur, wofür es im Code einen Schreiber
# gibt. Verzeichnisse, die sonst noch unter MEDIA_ROOT liegen, bleiben
# unberührt, egal wie sie heißen.
ZWISCHENABLAGEN = (GML_VERZEICHNIS, GPKG_VERZEICHNIS, SLD_VERZEICHNIS)

# Dateinamen, die die drei Helfer beim Schreiben über eine temporäre Datei
# hinterlassen ("ziel.gml.tmp4711"): os.replace ist der eigentliche Übergabe-
# punkt. Wird der Worker beim Schreiben getötet, bleibt das Gelege liegen —
# die Aufräumschleifen der Helfer finden es nicht, weil sie nur auf die
# Endung der Zieldatei hören (gemessen: eine .gpkg.tmp999999 überlebte alles).
TEMP_MUSTER = re.compile(r"\.tmp\d+$")

# Jünger als diese Frist wird kein Temp-Gelege angefasst: ein laufender
# Worker hält gerade genau so eine Datei offen, und das Löschen unter ihm weg
# ließe seinen os.replace fehlschlagen. Geschrieben und übergeben werden
# diese Dateien in Sekundenbruchteilen.
TEMP_MINDESTALTER_SEKUNDEN = 3600


def menschen_groesse(bytes_zahl):
    """Bytes als knappe deutsche Angabe (1,7 MB statt 1782576).

    Komma als Dezimaltrenner, weil die Oberfläche deutsch ist und die Zahl
    nur für Menschen ist — die Warnung in AGENTS.md 5.1 gegen lokalisierte
    Zahlen gilt für technische Ausgaben (WMS-BBOX, XML-Dezimal), nicht für
    eine Volumen-Spalte."""
    groesse = float(bytes_zahl)
    for einheit in ("B", "kB", "MB", "GB", "TB"):
        if groesse < 1024 or einheit == "TB":
            if einheit == "B":
                return "%d %s" % (int(groesse), einheit)
            return ("%.1f %s" % (groesse, einheit)).replace(".", ",")
        groesse /= 1024.0


def _grund():
    """Der absolute, aufgelöste MEDIA_ROOT — Bezugspunkt aller Prüfungen."""
    return os.path.realpath(str(settings.MEDIA_ROOT))


def _verzeichnis(name):
    """Absoluter Pfad einer bekannten Zwischenablage, sonst ValueError.

    Dreifache Absicherung: der Name muss zu den bekannten Zwischenablagen
    gehören, der aufgelöste Pfad muss ein unmittelbares Kind von MEDIA_ROOT
    sein (ein Symlink auf /etc würde hier hängen bleiben), und es muss ein
    Verzeichnis sein.
    """
    if name not in ZWISCHENABLAGEN:
        raise ValueError("unbekanntes Verzeichnis: %r" % (name,))
    grund = _grund()
    aufgelost = os.path.realpath(os.path.join(grund, name))
    if os.path.dirname(aufgelost) != grund:
        raise ValueError("Verzeichnis liegt nicht unter MEDIA_ROOT: %r" % (name,))
    return aufgelost


def _dateien(pfad):
    """(Dateipfade) einer Zwischenablage: reguläre Dateien, keine Symlinks.

    Symlinks werden nicht betreten und nicht gelöscht — ein durchgereichter
    Link könnte außerhalb von MEDIA_ROOT löschen. Unterordner kommen nicht
    vor, weil die Helfer flach schreiben; tauchte einer doch auf, bliebe er
    ungeöffnet.
    """
    if not os.path.isdir(pfad):
        return []
    treffer = []
    for eintrag in sorted(os.listdir(pfad)):
        datei = os.path.join(pfad, eintrag)
        if os.path.islink(datei) or not os.path.isfile(datei):
            continue
        treffer.append(datei)
    return treffer


def bestand(name):
    """Volumensangaben einer Zwischenablage für die Oberfläche."""
    pfad = _verzeichnis(name)
    vorhaben = os.path.isdir(pfad)
    dateien = _dateien(pfad) if vorhaben else []
    groessen = []
    aeltestes = None
    temp_dateien = []
    temp_bytes = 0
    jetzt = datetime.datetime.now()
    for datei in dateien:
        try:
            info = os.stat(datei)
        except OSError:
            continue                                    # eben erst weggeräumt
        groessen.append(info.st_size)
        alter = datetime.datetime.fromtimestamp(info.st_mtime)
        if aeltestes is None or alter < aeltestes:
            aeltestes = alter
        if TEMP_MUSTER.search(datei) and (jetzt - alter).total_seconds() \
                > TEMP_MINDESTALTER_SEKUNDEN:
            temp_dateien.append(datei)
            temp_bytes += info.st_size
    return {
        "name": name,
        "pfad": pfad,
        "existiert": vorhaben,
        "dateien": len(dateien),
        "bytes": sum(groessen),
        "groesse": menschen_groesse(sum(groessen)),
        "aeltestes": aeltestes,
        "temp_zahl": len(temp_dateien),
        "temp_groesse": menschen_groesse(temp_bytes),
        "temp_dateien": temp_dateien,
    }


def _verwaertet(datei, jetzt):
    """True, wenn die Datei ein Temp-Gelege jenseits der Frist ist.

    Verschwindet sie zwischen Verzeichnisliste und Nachschlagen (ein anderer
    Worker hat sie gerade übergeben), gilt sie als nicht verwaist: hier wird
    nichts gelöscht, was wir nicht gesehen haben."""
    if not TEMP_MUSTER.search(datei):
        return False
    try:
        alter = (jetzt - datetime.datetime.fromtimestamp(
            os.stat(datei).st_mtime)).total_seconds()
    except OSError:
        return False
    return alter > TEMP_MINDESTALTER_SEKUNDEN


def leeren(name, nur_temp=False):
    """Löscht die Dateien einer Zwischenablage; (Anzahl, Bytes) als Ergebnis.

    nur_temp=True betrifft ausschließlich verwaiste Temp-Gelege jenseits der
    Frist — das ist der gefahrlose Knopf für den laufenden Betrieb, weil die
    übrigen Dateien beim nächsten Zugriff ohnehin neu geschrieben werden.
    """
    pfad = _verzeichnis(name)
    dateien = _dateien(pfad)
    if nur_temp:
        dateien = [d for d in dateien if _verwaertet(d, datetime.datetime.now())]
    geloescht = 0
    bytes_frei = 0
    for datei in dateien:
        try:
            bytes_frei += os.stat(datei).st_size
            os.remove(datei)
            geloescht += 1
        except OSError:
            logger.warning("OWS-Zwischenablage: %s konnte nicht gelöscht "
                           "werden", datei, exc_info=True)
    logger.info("OWS-Zwischenablage %s: %d Dateien, %s Bytes gelöscht "
                "(nur_temp=%s)", name, geloescht, bytes_frei, nur_temp)
    return geloescht, bytes_frei


def ows_zwischenablagen(request):
    """Die Seite selbst — über admin.site.admin_view nur für Personal."""
    if request.method == "POST":
        name = request.POST.get("verzeichnis", "")
        nur_temp = request.POST.get("aktion") == "temp"
        if request.POST.get("bestaetigt") != "1" and not nur_temp:
            messages.error(request,
                           "Bitte mit dem Häkchen bestätigen — „Alles leeren“ "
                           "löscht den gesamten Bestand des Verzeichnisses.")
        else:
            try:
                anzahl, bytes_frei = leeren(name, nur_temp=nur_temp)
            except ValueError as fehler:
                messages.error(request, "Abgewiesen: %s" % fehler)
            else:
                messages.success(
                    request, "%s: %d Dateien gelöscht (%s frei)."
                             % (name, anzahl, menschen_groesse(bytes_frei)))
    eintraege = []
    for name in ZWISCHENABLAGEN:
        try:
            eintraege.append(bestand(name))
        except ValueError:                          # kann hier nicht passieren
            continue
    return render(request, "admin/xplanung_light/ows_zwischenablagen.html", {
        "eintraege": eintraege,
        "media_root": _grund(),
        "temp_frist_minuten": TEMP_MINDESTALTER_SEKUNDEN // 60,
        **admin.site.each_context(request),
    })
