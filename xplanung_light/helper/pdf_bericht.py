"""
Textbausteine für den PDF-Bericht der Beteiligungsbeiträge.

Der Bericht in ``views/beteiligung.py`` baut reportlab-``Paragraph``-Objekte und
setzt dabei Felder aus Beiträgen, Anhängen und Plänen aneinander vorbei in einen
Markup-String. reportlab interpretiert genau dieses Markup, und das auf zwei Arten
(Messung mit reportlab 5.1.0 in dieser Arbeitsumgebung):

* **Zerstörbar.** Ein Beitragstitel ``Einwand <b>wichtig`` öffnet einen Fett-Bereich,
  der nie geschlossen wird; der Paragraph-Bau wirft ``ValueError``. Die PDF-Route
  endete mit einer 500 — ein einzelner Beitrag genügt, und Beiträge sind anonym
  möglich. Die Gemeinde kann ihren Beteiligungsbericht dann nicht mehr erstellen,
  auch nicht für die übrigen Beiträge des Verfahrens. Dasselbe gilt für den
  Anhangsnamen, die E-Mail-Adresse und den Planamen.
* **Fremdgesteuert.** Ausgewogenes Markup wird still schluckend als Auszeichnung
  gesetzt: ``<b>wichtig</b>`` erschien in Fett, ``<a href>`` und ``<link href>``
  wurden zu anklickbaren Links, ``<img src>`` zu einem Bild. In einem behördlichen
  PDF, das die Gemeinde verteilt, entscheidet dann der Verfasser des Beitrags über
  Auszeichnung und Links.

Beim Link-Verweis kommt beides zusammen: ein ``href`` aus dem Rich-Text-Editor mit
einem Anführungszeichen bricht aus dem Attribut aus. Gemessener Ausgabewert des
Umwandlers für den Verweis ``p" ><img src="http://127.0.0.1:9/b.png"`` war
``<a href="p" ><img src="http://127.0.0.1:9/b.png"" color="blue">…`` — reportlab
holt externe Bilder beim Bauen des Berichts, und ``javascript:`` sowie ``data:``
gelangten unverändert in das Link-Ziel des PDFs.

Nicht geflochten werden muss, was kein Markup parsen: einfache
Zeichenketten-Zellen einer ``Table`` zeichnet reportlab als Wortlaut (gemessen:
``A <b c`` in einer Zelle wirft keinen Fehler und erscheint unverändert). Wer dort
dennoch fluchtet, lässt die Gemeinde ``&lt;b&gt;`` im Bericht lesen — die
Zugehörigkeit einer Stelle zu dieser oder jener Art entscheidet, ob geflochten wird.
Ebenso unverändert bleiben die Felder, deren Werte die Modelle auf eine Auswahl
fester Werte prüfen (``beruecksichtigung``, ``typ``) und die Dateinamen der Anhänge:
Djangos Speicherpfad vertilgt die Markup-Zeichen beim Speichern (gemessen:
``foto<b>"1.jpg`` landet als ``fotob1.jpg``).
"""

from django.utils.html import escape

from xplanung_light.helper.links import ERLAUBTE_LINK_SCHEMATA, erlaubte_url

# Die Liste liegt seit dem Rich-Text-Zweig (Audit-Befund 3) an einer Stelle, in
# helper/links.py — Bericht und Template-Filter teilen sie sich, damit ein Schema
# nicht dem einen entkommt und im anderen durchgeht. Der Name bleibt hier hergeholt,
# weil die Tests ihn an dieser Stelle prüfen.
__all__ = ["ERLAUBTE_LINK_SCHEMATA", "bericht_link", "bericht_text"]


def bericht_text(wert):
    """
    Flieht Nutzertext so, dass reportlab ihn als Wortlaut setzt.

    PARAMETER:
        wert: Beliebiger Wert; None wird zu "", Zahlen und Daten werden zu Text.

    RÜCKGABE:
        Zeichenkette für einen Paragraph-String.

    Genommen wird die Escape-Funktion von Django (``& < > " '``). Die Wahl ist
    gemessen: reportlab akzeptiert die Zeichenketten und ``Paragraph.getPlainText()``
    führt sie auf den Ausgangstext zurück — unauffällige Titel, Namen und Adressen
    erscheinen also unverändert, nur die Markup-Zeichen verlieren ihre Wirkung.

    Die Anführungszeichen gehören mit dazu, weil die Aufrufstellen die Werte in
    Markup-Strings einsetzen, die selbst Attribute enthalten (``<b>Titel:</b> …``
    und Anlagenzeilen mit ``<link href="…">``); ohne Flucht der Anführungszeichen
    wäre der Wert an diesen Stellen aus dem Attribut heraus entkommen.
    """
    if wert is None:
        return ""
    return escape(str(wert))


def bericht_link(wert):
    """
    Lässt für ein Link-Ziel im Bericht nur http, https und mailto zu.

    PARAMETER:
        wert: Der Verweis aus dem Rich-Text-Editor oder eine selbst gebaute URL.

    RÜCKGABE:
        Geflietener Verweis, der in ein ``href``-Attribut gesetzt werden darf, oder
        ``None``, wenn das Schema nicht erlaubt ist. Die Aufrufstelle lässt dann den
        Anker ganz weg und setzt den Text unverändert.

    Erlaubt ist nur, was mit einem der drei Schemata beginnt — geprüft wird gegen
    die Kleinreibung, damit ``HTTPS://`` nicht als unbekannt durchfällt. Alles
    andere, auch ein protocolrelativer Verweis ``//host/pfad``, wird verworfen. Die
    Prüfung ist eine Erlaubnisliste: gefährlich wäre allein, ein fremdes Ziel
    durchzulassen, die Umgehung über ``java\\nscript:`` oder führende Steuerzeichen
    fällt deshalb auf die sichere Seite. Der übernehmbare Wert wird geflochten,
    damit ein Anführungszeichen im Verweis nicht aus dem Attribut ausbricht.

    Dass kein Ersatzwert gesetzt wird, ist gemessen, nicht Geschmack: reportlab
    liest ``#`` als Ziel innerhalb des Dokuments. Ein Absatz ``<a href="#">Text</a>``
    baut und zeichnet noch, beim **Schreiben** des PDFs aber wirft reportlab
    ``ValueError: format not resolved, probably missing URL scheme or undefined
    destination target for ''`` — der Bericht wäre also an genau der Stelle wieder
    kaputt, die dieser Zweig repariert. Ein leeres Ziel (``href=""``) schreibt zwar
    ein PDF, hinterlässt aber eine klickbare Fläche ohne Wirkung. Beides taugt nicht,
    ein Text ohne Anker ist die ehrliche Entsprechung von „kein Ziel".

    Die Schema-Prüfung selbst liegt seit dem Rich-Text-Zweig in
    ``helper/links.erlaubte_url``; hier wird nur das Ergebnis für reportlab geflochten.
    """
    ziel = erlaubte_url(wert)
    if ziel is None:
        return None
    return escape(ziel)
