"""
Link-Ziele, die die Anwendung in eine Ausgabe lässt.

Zwei Stellen bringen Verweise aus dem Rich-Text-Editor in eine Ausgabe: das Template
``richtext/marks/simple_link.html`` (über ``{% render_richtext %}`` auf den Seiten der
Sachbearbeitung, gemessen an ``beteiligungbeitrag_detail.html``,
``beitragstellungnahme_list.html``, ``gastbeteiligungbeitrag_detail.html`` und dem
offenen Beitragsformular) und der PDF-Bericht der Beteiligungen
(``helper/pdf_bericht.py``). Beide fragen hier nach, damit die Liste nicht
auseinanderläuft.

Der Editor schreibt einen Verweis als Mark ``simple_link`` mit ``attrs.href`` in das
JSON-Feld ``beschreibung``. Das Feld ist ein unvalidiertes JSON-Feld: die Prüfung des
Formulars lässt jeden Wortlaut durch, auch ``javascript:alert(document.cookie)``
(gemessen 9.12.2026, Audit-Befund 3 — ``feld.clean()`` mit Zeichenkette und mit
Wörterbuch, beide Male durchgelassen). Ein Ende-zu-Ende-Durchlauf durch das offene
Beitragsformular — CSRF-Token von der Formularseite geholt, JSON-POST mit
AJAX-Header, ohne Anmeldung — speicherte den Beitrag und lieferte auf den beiden
Sachbearbeitungsseiten wörtlich

    <a href="javascript:alert(document.cookie)">Bitte um Pruefung.</a>

Ein Ausbruch aus dem Attribut ist dagegen nicht möglich: die Vorlage gibt den Wert
über ``{{ attrs.href }}`` aus, Djangos Autoescape flechtet ``"`` zu ``&quot;``
(gemessen: ``x" onclick="alert(1)"`` wird zu ``href="x&quot; onclick=&quot;alert(1)"``).
Offen bleibt damit genau eine Frage — welches Schema das Ziel hat. Ausführung braucht
zudem einen Klick der Sachbearbeitung, der Befund ist mittelmäßig.

Die Antwort ist eine Erlaubnisliste, keine Verbotsliste: was nicht http, https oder
mailto ist, wird verworfen. Eine Verbotsliste wäre hier sicherheitstechnisch nichts
wert, weil ``data:``, ``vbscript:``, ``view-source:``, ``blob:`` und was noch alles
ausführbar oder einbettbar ist, sich nicht vollständig aufzählen lässt. Ein
protocolrelativer Verweis (``//host/pfad``) ist ebenfalls weg: er gilt als http-Ziel
und würde einen allenfalls auf ``https`` gerichteten Präfixvergleich umgehen.

Das Weglassen betrifft nur den Anker. Der Text des Marks bleibt lesbar, die Aufruf-
stellen setzen ihn unverändert — ein unsichtbarer Beitragstext wäre für die Gemeinde
schlimmer als ein nicht anklickbarer Verweis.
"""

# Schemata, die ein Link bekommen darf. Klein geschrieben und mit Doppelpunkt oder
# Doppelschrägstrich, weil gegen den klein geschriebenen Wortlaut geprüft wird.
ERLAUBTE_LINK_SCHEMATA = ("http://", "https://", "mailto:")


def erlaubte_url(wert):
    """
    Gibt den Verweis zurück, wenn sein Schema erlaubt ist, sonst ``None``.

    PARAMETER:
        wert: Der Verweis aus dem Rich-Text-Editor oder eine selbst gebaute URL;
            auch ``None``, Zahlen und fremde Typen sind erlaubt.

    RÜCKGABE:
        Die Zeichenkette ohne führenden und abschließenden Leerraum, **ungeflüchtet**,
        oder ``None``, wenn das Schema nicht erlaubt ist oder der Wert leer ist.

    Ungeflüchtet ist die Zusage, weil die Aufrufstellen unterschiedlich ausgeben: Das
    Template flüchtet selbst (Autoescape in einem Attribut), der PDF-Bericht flüchtet
    mit Djangos ``escape()`` für reportlab. Wer hier schon flüchtete, bekäme eine
    doppelte Flucht — die Gemeinde läse ``&amp;`` in der Anzeige.

    ``strip()`` vor dem Vergleich ist keine Bequemlichkeit, sondern Teil der Prüfung:
    ``" https://x"`` wäre sonst ein unbekanntes Wortlaut und fiele durch, während es
    der Browser als http-Ziel liest. Führende Steuerzeichen innerhalb des Schemas
    (``java\\nscript:``) fallen dagegen auf die sichere Seite — sie beginnen nicht mit
    einem der drei Präfixe.
    """
    if not wert:
        return None
    wert = str(wert).strip()
    if not wert.lower().startswith(ERLAUBTE_LINK_SCHEMATA):
        return None
    return wert
