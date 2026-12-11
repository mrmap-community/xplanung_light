from django import template
from django.core.files.storage import default_storage
import mimetypes

register = template.Library()
"""
Funktionen, die genutzt werden, um Informationen zu den verwalteten Dateien
in den Templates abrufen zu können.
Wird alternativ zu jeweils zu definierenden @property-Funktionen an den Modellen
verwendet.
"""


@register.filter
def file_exists(file_field):
    """
    Die Funtion prüft die Existenz eines in der Datenbank definierten
    Files im storage. Falls eine Datei per hand gelöscht wurde, kann das damit abgefangen werden.
    """
    if not file_field:
        return False
    return default_storage.exists(file_field.name)


@register.filter
def mime_type(file_field):
    if not file_field:
        return ""
    # Errät den MIME-Type anhand des Dateinamens (z. B. 'application/pdf')
    guessed_type, _ = mimetypes.guess_type(file_field.name)
    return guessed_type or "application/octet-stream"
