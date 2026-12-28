"""Anmeldesperre nach fehlgeschlagenen Anmeldeversuchen.

Was wird geprüft: Das Zählen fehlgeschlagener Anmeldeversuche im
Login-Formular, die Sperre ab dem in `XPLANUNG_LIGHT_CONFIG` gesetzten
Grenzwert (Default 4), ihr automatisches Verfallen nach
`sperre_dauer_minuten` (Default 60 Minuten), das Zurücksetzen durch
erfolgreiche Anmeldung, Admin-Aktion und management-kommando — und dass
unbekannte Nutzernamen keinen Zähler hinterlassen.

Warum: Ohne Grenze lässt sich der Login Pfad für Pfad mit einer
Passwortliste durchprobieren; eine Sperre nach wenigen Fehlversuchen ist
die einfache Gegenmaßnahme. Sie darf nicht auf `is_active` liegen — das
Feld steuert bereits den Aktivierungs-Flow (bestätigte E-Mail), und ein
gesperrtes Konto würde sonst die Meldung „Bitte E-Mail bestätigen“
ziehen, obwohl das Passwort richtig war. Auch Administratoren werden
gesperrt (kein Ausschluss); deshalb ist die Sperre von vornherein
zeitlich begrenzt und es gibt Admin-Aktion und Kommando als Ausweg.

Erwartung: der vierte Fehlversuch sperrt (bei überschriebenem Grenzwert
der entsprechende), die Sperre meldet sich unterscheidbar von der
Aktivierungsmeldung und blockiert auch das richtige Passwort, nach
Ablauf der Dauer greift das richtige Passwort wieder, ein erfolgreicher
Login setzt den Zähler auf null zurück.
"""

from datetime import timedelta

from django.contrib import admin
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from xplanung_light.models import LoginSperre

User = get_user_model()

PASSWORT = "S1cheresPasswort!"
FALSCH = "falschesPasswort123"


def konfig(**schluessel):
    """Settings-Dekorator, der die bestehende Konfiguration ergaenzt statt
    das ganze Dictionary zu ersetzen (die View pfad liest weitere
    Schluessel)."""
    wert = dict(settings.XPLANUNG_LIGHT_CONFIG)
    wert.update(schluessel)
    return override_settings(XPLANUNG_LIGHT_CONFIG=wert)


class AnmeldeSperreTests(TestCase):
    """Zaehlen, Sperren, Verfallen, Zuruecksetzen — am echten Login-Formular."""

    def setUp(self):
        self.user = User.objects.create_user(username="sperruser",
                                             password=PASSWORT,
                                             email="sperruser@example.org")
        self.verwalter = User.objects.create_superuser(
            username="verwalter", password=PASSWORT,
            email="verwalter@example.org")
        self.url = reverse("login")

    def _admin_client(self):
        from django.test import Client
        client = Client()
        client.force_login(self.verwalter)
        return client

    def _anmelden(self, username="sperruser", passwort=FALSCH):
        return self.client.post(self.url, {"username": username,
                                           "password": passwort})

    def test_vier_fehlversuche_sperren_konto(self):
        """Was wird geprüft: Der Default-Grenzwert von vier Fehlversuchen.
        Warum: Er ist die eigentliche Schutzschwelle — vorher steht das
        System für beliebig viele Durchläufe offen. Erwartung: nach vier
        falschen Passwoertern traegt das Konto eine aktive Sperre mit
        Zaehler 4; das anschiessend richtige Passwort wird mit der
        Sperre-Meldung abgewiesen (und sagt gerade nicht, dass das
        Passwort stimmte)."""
        for _ in range(3):
            antwort = self._anmelden()
            self.assertEqual(antwort.status_code, 200)
        sperre = LoginSperre.objects.get(user=self.user)
        self.assertEqual(sperre.fehlversuche, 3)
        self.assertIsNone(sperre.gesperrt_seit,
                          "bei drei von vier Fehlversuchen darf noch nichts "
                          "gesperrt sein")
        antwort = self._anmelden()
        self.assertEqual(antwort.status_code, 200)
        sperre.refresh_from_db()
        self.assertIsNotNone(sperre.gesperrt_seit)
        self.assertEqual(sperre.fehlversuche, 4)
        antwort = self._anmelden(passwort=PASSWORT)
        self.assertContains(antwort, "gesperrt", status_code=200)
        self.assertNotIn("_auth_user_id", self.client.session)

    @konfig(max_fehlversuche=2)
    def test_grenzwert_kommt_aus_der_konfiguration(self):
        """Was wird geprüft: Ein geaenderter Grenzwert. Warum: Die Grenze
        soll ohne Code-Änderung justierbar sein (audit-Grund). Erwartung:
        schon der zweite Fehlversuch sperrt."""
        self._anmelden()
        self._anmelden()
        sperre = LoginSperre.objects.get(user=self.user)
        self.assertIsNotNone(sperre.gesperrt_seit)

    def test_erfolgreiche_anmeldung_setzt_zaehler_zurueck(self):
        """Was wird geprüft: Der Zaehler nach einem erfolgreichen Login.
        Warum: Ein sich ueber Tage aufsummierender Zaehler wuerde
        Fehlversuche aus laengst vergessenen Tippfehlern zu einer Sperre
        addieren. Erwartung: erfolgreiche Anmeldung stellt auf null —
        danach braucht es wieder die volle Zahl bis zur Sperre."""
        self._anmelden()
        self._anmelden()
        antwort = self.client.post(self.url, {"username": "sperruser",
                                              "password": PASSWORT})
        self.assertEqual(antwort.status_code, 302)
        sperre = LoginSperre.objects.get(user=self.user)
        self.assertEqual(sperre.fehlversuche, 0)
        self.client.logout()
        for _ in range(3):
            self._anmelden()
        sperre.refresh_from_db()
        self.assertIsNone(sperre.gesperrt_seit,
                          "nach Zuruecksetzung muss wieder der volle "
                          "Grenzwert benoetigt werden")

    def test_sperre_faellt_nach_dauer_ab(self):
        """Was wird geprüft: Das automatische Verfallen der Sperre. Warum:
        Ohne Frist landet jeder Tippfehler in der Verwaltung — und ohne
        Ausweg auch jeder ausgesperrte Administrator; die Frist
        (Default 60 Minuten) haelt den Aufwand begrenzt. Erwartung: ist
        die Sperre aelter als `sperre_dauer_minuten`, greift das richtige
        Passwort wieder und der Zaehler beginnt von vorn."""
        for _ in range(4):
            self._anmelden()
        sperre = LoginSperre.objects.get(user=self.user)
        sperre.gesperrt_seit = (timezone.now()
                                - timedelta(minutes=61))
        sperre.save(update_fields=["gesperrt_seit"])
        antwort = self.client.post(self.url, {"username": "sperruser",
                                              "password": PASSWORT})
        self.assertEqual(antwort.status_code, 302)
        sperre.refresh_from_db()
        self.assertEqual(sperre.fehlversuche, 0)

    @konfig(sperre_dauer_minuten=None)
    def test_sperre_ohne_dauer_bleibt_bis_zum_zuruecksetzen(self):
        """Was wird geprüft: `sperre_dauer_minuten = None`. Warum: fuer
        Haelte mit strenger Politik soll die Sperre bis zum Eingriff der
        Verwaltung gelten. Erwartung: auch eine 61 Minuten alte Sperre
        blockiert noch."""
        for _ in range(4):
            self._anmelden()
        sperre = LoginSperre.objects.get(user=self.user)
        sperre.gesperrt_seit = (timezone.now()
                                - timedelta(minutes=61))
        sperre.save(update_fields=["gesperrt_seit"])
        antwort = self.client.post(self.url, {"username": "sperruser",
                                              "password": PASSWORT})
        self.assertContains(antwort, "gesperrt", status_code=200)

    def test_aktivierungsfall_zaehlt_nicht_und_meldet_nicht_sperre(self):
        """Was wird geprüft: Das inaktive Konto mit richtigem Passwort.
        Warum: Es loest die Aktivierungs-Meldung der
        `AktivierungsAuthenticationForm` aus — ein Passwort-Fehler ist es
        nicht, und die neue Sperre-Meldung duerfte diesen Fall nicht
        ueberdecken. Erwartung: Aktivierungs-Hinweis, kein Zaehler."""
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        antwort = self.client.post(self.url, {"username": "sperruser",
                                              "password": PASSWORT})
        self.assertContains(antwort, "noch nicht aktiviert", status_code=200)
        self.assertEqual(LoginSperre.objects.count(), 0)

    def test_unbekannter_nutzername_legt_keine_sperre_an(self):
        """Was wird geprüft: Fehlversuche gegen einen nicht vorhandenen
        Namen. Warum: Wuerden sie Zaehlerzeilen anlegen, koennte die
        Tabelle beliebig vollgeschrieben werden — Die Dos-Flaeche.
        Erwartung: keine einzige Sperrenzeile."""
        for _ in range(6):
            self._anmelden(username="gibtsnicht")
        self.assertEqual(LoginSperre.objects.count(), 0)

    def test_gross_kleinschreibung_zaehlt_gemeinsam(self):
        """Was wird geprüft: Fehlversuche mit wechselnder
        Gross-/Kleinschreibung desselben Namens. Warum: Der Lookup im
        Formular (und damit die Anmeldung selbst) ist case-insensitiv —
        eine case-sensitive Sperre waere ein Umweg um sie herum.
        Erwartung: ein Zaehler fuer beide Schreibweisen."""
        self._anmelden(username="SperrUser")
        self._anmelden(username="SPERRUSER")
        self.assertEqual(LoginSperre.objects.count(), 1)
        sperre = LoginSperre.objects.get(user=self.user)
        self.assertEqual(sperre.fehlversuche, 2)

    def test_admin_aktion_hebt_sperre_auf(self):
        """Was wird geprüft: Die Admin-Aktion zum Entsperren. Warum: Sie
        ist der vom Menschen bediente Rueckweg, ohne Datenbank-
        Handarbeit. Erwartung: Zaehler und Sperre sind zurueckgesetzt."""
        from xplanung_light.admin import LoginSperreAdmin
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.test import RequestFactory
        for _ in range(4):
            self._anmelden()
        modeladmin = LoginSperreAdmin(LoginSperre, admin.site)
        request = RequestFactory().post("/")
        request.session = self.client.session  # SessionStorage im FallbackStorage
        request._messages = FallbackStorage(request)
        modeladmin.aufheben(request, LoginSperre.objects.all())
        sperre = LoginSperre.objects.get(user=self.user)
        self.assertEqual(sperre.fehlversuche, 0)
        self.assertIsNone(sperre.gesperrt_seit)

    def test_kommando_setzt_sperre_zurueck(self):
        """Was wird geprüft: Das management-kommando als Sicherheitsnetz.
        Warum: Da auch Administratoren gesperrt werden, muss es einen Weg
        ohne den (versperrten) Admin gibt. Erwartung: Sperre und Zaehler
        zurueckgesetzt; fuer einen fremden Namen ein Kommando-Fehler."""
        from django.core.management.base import CommandError
        for _ in range(4):
            self._anmelden()
        call_command("login_sperre_zuruecksetzen", "SPERRuser")
        sperre = LoginSperre.objects.get(user=self.user)
        self.assertEqual(sperre.fehlversuche, 0)
        self.assertIsNone(sperre.gesperrt_seit)
        with self.assertRaises(CommandError):
            call_command("login_sperre_zuruecksetzen", "gibtsnicht")

    def test_admin_liste_zeigt_email_und_sucht_danach(self):
        """Was wird geprüft: Die E-Mail-Spalte der Anmeldesperren-Liste und
        die Suche danach. Warum: Meldungen („komme nicht mehr rein“)
        erreichen die Verwaltung mit E-Mail-Adressen, nicht mit
        Nutzernamen — ohne Spalte und Suche ware der Umweg ueber die
        Nutzerliste noetig. Erwartung: die Adresse steht in der Liste,
        und der Suchlauf q= trifft genau das eine Konto."""
        LoginSperre.buche_fehlschlag(self.user)
        anderer = User.objects.create_user(username="anderer",
                                           password=PASSWORT,
                                           email="anderer@example.org")
        LoginSperre.buche_fehlschlag(anderer)
        client = self._admin_client()
        url = reverse("admin:xplanung_light_loginsperre_changelist")
        self.assertContains(client.get(url), "sperruser@example.org")
        gefiltert = client.get(url, {"q": "sperruser@example.org"})
        self.assertContains(gefiltert, "sperruser")
        self.assertNotContains(gefiltert, ">anderer<",
                               status_code=200,
                               msg_prefix="die Suche darf das andere Konto "
                                          "nicht zeigen")

    def test_leere_liste_weist_auf_aktion_und_kommando_hin(self):
        """Was wird geprüft: Der Hinweistext der leeren Anmeldesperren-
        Liste. Warum: Bei leerem Ergebnis blendet Django den Aktions-
        Auswahlkasten aus — ohne Hinweis haelt man die fehlende
        Ruecksetzung fuer einen Fehler (im Testsystem so aufgetreten).
        Erwartung: bei null Sperren erklaert der Hinweis die Leere und
        nennt das Kommando; sobald eine Sperre existiert, verschwindet
        der Hinweis wieder."""
        client = self._admin_client()
        url = reverse("admin:xplanung_light_loginsperre_changelist")
        antwort = client.get(url)
        self.assertEqual(antwort.status_code, 200)
        self.assertContains(antwort, "Keine Anmeldesperren vorhanden")
        self.assertContains(antwort, "login_sperre_zuruecksetzen")
        LoginSperre.buche_fehlschlag(self.user)
        self.assertNotContains(client.get(url),
                               "Keine Anmeldesperren vorhanden")
