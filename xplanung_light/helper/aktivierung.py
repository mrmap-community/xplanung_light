"""
Bestätigung der E-Mail-Adresse bei der Registrierung.

Neue Konten werden inaktiv angelegt (is_active=False). Die Nutzer bekommen eine Mail mit einem
signierten Link; erst nach dem Aufruf des Links wird das Konto aktiviert.
Die Texte der Mail stehen in den Templates xplanung_light/email/registrierung_aktivierung.(html|txt).
"""
import logging

from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

logger = logging.getLogger(__name__)


class AktivierungsTokenGenerator(PasswordResetTokenGenerator):
    """
    Eigener Token-Generator. Eigener key_salt, damit ein Token aus einer Passwort-Reset-Mail nicht
    zur Aktivierung taugt (und umgekehrt). is_active fließt in den Hash ein: der Link ist damit nach
    der Aktivierung nicht mehr gültig. Die Gültigkeitsdauer folgt settings.PASSWORD_RESET_TIMEOUT.
    """
    key_salt = "xplanung_light.helper.aktivierung.AktivierungsTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        return f"{super()._make_hash_value(user, timestamp)}{user.is_active}"


aktivierungs_token_generator = AktivierungsTokenGenerator()


def aktivierungs_link(request, user):
    """Absoluter Link zur Aktivierung des Kontos (https, wenn so konfiguriert)."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = aktivierungs_token_generator.make_token(user)
    link = request.build_absolute_uri(
        reverse("register-activate", kwargs={"uidb64": uid, "token": token}))
    if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https']:
        link = link.replace('http://', 'https://')
    return link


def sende_aktivierungsmail(request, user):
    """
    Schickt die Aktivierungsmail. Liefert True, wenn der Versand geklappt hat; Fehler werden
    protokolliert und führen nicht zu einem 500er.
    """
    kontakt = settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']
    context = {
        "username": user.get_username(),
        "activation_link": aktivierungs_link(request, user),
        "metadata_contact": kontakt,
    }
    html_content = render_to_string(
        "xplanung_light/email/registrierung_aktivierung.html", context=context)
    text_content = render_to_string(
        "xplanung_light/email/registrierung_aktivierung.txt", context=context)
    email = EmailMultiAlternatives(
        subject="XPlanung-light - Bitte bestätigen Sie Ihre E-Mail-Adresse",
        body=text_content,
        from_email=kontakt['email'],
        to=[str(user.email)],
        reply_to=[kontakt['email']],
    )
    email.attach_alternative(html_content, "text/html")
    try:
        email.send(fail_silently=False)
    except Exception:
        logger.exception("Aktivierungsmail an Nutzer %s konnte nicht versendet werden", user.pk)
        return False
    return True
