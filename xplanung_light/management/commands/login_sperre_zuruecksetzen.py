"""Setzt Anmeldesperre und Fehlversuchszaehler eines Kontos zurueck.

Sicherheitsnetz: da auch Administratoren gesperrt werden (ihrer sind das
beliebteste Ziel), muss es einen Weg ohne den versperrten Admin gibt —
die zeitliche Grenze der Sperre allein reicht dafuer nicht, wenn sie per
`sperre_dauer_minuten = None` auf unbegrenzt gestellt ist.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from xplanung_light.models import LoginSperre

User = get_user_model()


class Command(BaseCommand):
    help = ("Hebt die Anmeldesperre eines Kontos auf und setzt den "
            "Fehlversuchszähler zurück.")

    def add_arguments(self, parser):
        parser.add_argument("nutzername", nargs=1)

    def handle(self, *args, **options):
        name = options["nutzername"][0]
        # case-insensitiv wie das Login-Formular selbst
        user = User.objects.filter(username__iexact=name).first()
        if user is None:
            raise CommandError("Es gibt keinen Nutzer '%s'." % name)
        sperre = getattr(user, "login_sperre", None)
        if sperre is None or (sperre.fehlversuche == 0
                              and sperre.gesperrt_seit is None):
            self.stdout.write("Keine aktive Anmeldesperre für '%s'."
                              % user.get_username())
            return
        sperre.fehlversuche = 0
        sperre.gesperrt_seit = None
        sperre.save(update_fields=["fehlversuche", "gesperrt_seit"])
        self.stdout.write(self.style.SUCCESS(
            "Anmeldesperre für '%s' aufgehoben." % user.get_username()))
