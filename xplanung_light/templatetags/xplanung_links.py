"""
Template-Filter für Verweise aus dem Rich-Text-Editor.

Der Editor legt einen Link als Mark ``simple_link`` mit ``attrs.href`` in das
JSON-Feld ``beschreibung``; ``{% render_richtext %}`` gibt es über die Vorlage
``richtext/marks/simple_link.html`` aus. Das Feld wird bei der Speicherung nicht auf
Verweise geprüft (Messung im Zweig, siehe ``helper/links.py``), die Vorlage des Pakets
setzt den Wortlaut unverändert in das ``href``-Attribut — ein ``javascript:``-Ziel
landet so in der Seite der Sachbearbeitung.

Der Filter prüft gegen dieselbe Erlaubnisliste wie der PDF-Bericht
(``helper/links.erlaubte_url``), damit ein Verweis nicht im einen Weg durchgeht und im
anderen scheitert.
"""

from django import template

from xplanung_light.helper.links import erlaubte_url

register = template.Library()


@register.filter(name="erlaubte_url")
def erlaubte_url_filter(wert):
    """
    Gibt den Verweis zurück, wenn sein Schema erlaubt ist, sonst einen leeren Text.

    PARAMETER:
        wert: Das ``href`` aus dem Rich-Text-Mark; ``None`` und fremde Typen erlaubt.

    RÜCKGABE:
        Ungeflüchtete Zeichenkette oder ``""``. Die Aufrufstelle prüft mit
        ``{% if %}`` und lässt den Anker dann ganz weg.

    Bewusst **nicht** ``mark_safe``: die Aufrufstelle sitzt in einem Template, und
    dessen Autoescape flüchtet das Attribut. Wer hier schon flüchtete, bekäme die
    doppelte Flucht — ``&amp;quot;`` statt eines Anführungszeichens. Der leere
    Rückgabewert statt ``None`` ist Annehmlichkeit für das ``{% if %}`` der Vorlage.
    """
    return erlaubte_url(wert) or ""
