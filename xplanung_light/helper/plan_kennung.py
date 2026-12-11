"""
Layer-Kennung und Eindeutigkeit der Plannummer.

Der Layername eines Plans im WMS/WFS lautet ``BPlan.<ags>.<nummer>`` bzw.
``FPlan.<ags>.<nummer>``. In Rheinland-Pfalz gilt für die Nummer die Konvention
``nummer.nummeraenderung`` (z. B. ``12.1``); der Standard selbst kennt nur ein
Textfeld ohne Vorgabe. Diese Konvention bleibt der Normalfall: Eine Nummer, die
als Layername taugt, wird unverändert verwendet. Das hält die Namen lesbar und
über Datenbank-Neuaufbauten hinweg stabil.

Taugt die Nummer nicht (Anführungszeichen, Backslash, Komma, ...), erzeugt
``erzeuge_kennung`` aus dem beliebigen Text eine kurze Kennung, die am Plan
gespeichert wird (``layer_kennung``) und danach unverändert bleibt. Die Kennung
wird aus einem SHA-256 des Textes abgeleitet. Derselbe Text liefert deshalb in
jeder Installation dieselbe Kennung; nur bei einer Kollision wird weitergesucht.

Eindeutig muss die Nummer je Gemeinde und Plantyp sein (``nummer_konflikte``),
sonst wären zwei Layer eines Dienstes nicht zu unterscheiden.
"""

import base64
import hashlib
import re
import unicodedata

# Länge des Feldes XPlan.nummer
MAX_NUMMER_LAENGE = 56

# Diese Zeichen vertragen sich nicht mit dem Layernamen: Anführungszeichen und
# Backslash zerstören das Mapfile, das Komma trennt Layernamen im Parameter LAYERS
# von GetMap, die übrigen sind in URLs und im XML der Capabilities heikel.
# Ebenso Steuerzeichen und jedes Leerzeichen außer dem einfachen. Bewusst eine
# Sperr- und keine Positivliste: Nummern wie ``12/2020`` oder ``Am Markt 3`` haben
# bisher funktioniert, ihre Layernamen dürfen sich nicht ändern.
_UNZULAESSIG = re.compile(r"""['"\\,&<>#%?]|[^\S ]|[\x00-\x1f\x7f]""")

KENNUNG_PRAEFIX = "k"
KENNUNG_ZEICHEN = 7
MAX_KENNUNG_LAENGE = 16


def nummer_ist_kennung(nummer):
    """True, wenn die Nummer unverändert als Teil des Layernamens taugt."""
    if nummer is None:
        return False
    nummer = str(nummer)
    if not nummer:
        return False
    if nummer != nummer.strip() or len(nummer) > MAX_NUMMER_LAENGE:
        return False
    return _UNZULAESSIG.search(nummer) is None


def erzeuge_kennung(text, ist_belegt):
    """
    Kurze, stabile Kennung (z. B. ``kq3m7zx2``) aus einem beliebigen Text.

    ``ist_belegt`` ist eine Funktion, die für einen Kandidaten sagt, ob er schon
    vergeben ist. Der erste freie Kandidat gewinnt: zuerst die Zeichen 0-6 des
    Hashes, bei Kollision 7-13 usw.; sind alle sieben Abschnitte belegt, wird ein
    Zähler angehängt.
    """
    normalisiert = unicodedata.normalize("NFKC", str(text)).strip().casefold()
    digest = hashlib.sha256(normalisiert.encode("utf-8")).digest()
    zeichen = base64.b32encode(digest).decode("ascii").rstrip("=").lower()
    for start in range(0, len(zeichen) - KENNUNG_ZEICHEN + 1, KENNUNG_ZEICHEN):
        kandidat = KENNUNG_PRAEFIX + zeichen[start:start + KENNUNG_ZEICHEN]
        if not ist_belegt(kandidat):
            return kandidat
    for zaehler in range(2, 1000):
        kandidat = KENNUNG_PRAEFIX + zeichen[:KENNUNG_ZEICHEN] + str(zaehler)
        if not ist_belegt(kandidat):
            return kandidat
    raise RuntimeError("Keine freie Layer-Kennung gefunden")  # pragma: no cover


def kennung_ist_belegt(plan_klasse, kandidat, ausser_pk=None):
    """Kandidat kollidiert mit einer Kennung oder einer Nummer eines Plans."""
    treffer = plan_klasse.objects.filter(layer_kennung=kandidat) | \
        plan_klasse.objects.filter(nummer=kandidat)
    if ausser_pk is not None:
        treffer = treffer.exclude(pk=ausser_pk)
    return treffer.exists()


def nummer_konflikte(plan_klasse, nummer, gemeinden, ausser_pk=None):
    """
    Pläne, die in einer der Gemeinden schon dieselbe Nummer führen.

    Liefert eine Liste aus ``(gemeinde, plan)``; leer heißt: frei. Als belegt gilt
    auch eine Nummer, die der gespeicherten Kennung eines anderen Plans entspricht,
    weil beide denselben Layernamen ergäben.
    """
    if not nummer:
        return []
    konflikte = []
    for gemeinde in gemeinden:
        treffer = plan_klasse.objects.filter(gemeinde=gemeinde, nummer=nummer)
        if hasattr(plan_klasse, "layer_kennung"):
            treffer = treffer | plan_klasse.objects.filter(gemeinde=gemeinde, layer_kennung=nummer)
        if ausser_pk is not None:
            treffer = treffer.exclude(pk=ausser_pk)
        plan = treffer.distinct().first()
        if plan is not None:
            konflikte.append((gemeinde, plan))
    return konflikte


def konflikt_meldung(nummer, konflikte):
    """Text für Formular- und Importfehler."""
    teile = [f"{gemeinde} (Plan »{plan.name}«)" for gemeinde, plan in konflikte]
    return (f"Die Nummer »{nummer}« ist in dieser Gemeinde bereits vergeben: " +
            "; ".join(teile) + ". Die Nummer muss je Gemeinde eindeutig sein.")
