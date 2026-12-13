"""
Tests: die Routen von django-organizations sind nicht mehr eingebunden (externer
Audit 9.12.2026, Befund 2).

``komserv/urls.py`` bandte zwei Routensätze des Pakets ein: ``organizations.urls`` unter
``/accounts/`` und das Einladungsbackend unter ``/invitations/``. Gemessen in dieser
Arbeitsumgebung, bevor etwas geändert war:

* **Jede angemeldete Person legte Organisationen an.** ``POST /accounts/add/`` mit
  ``name``, ``slug`` und ``email`` lieferte 302 und die Organisation stand in der Bank —
  ``OrganizationAddForm`` baut dabei ``OrganizationUser`` **und** ``OrganizationOwner``
  für die anlegende Person auf, die damit in demselben Moment Admin dieser Organisation
  war. Formular-GET vorher: 200.
* **Von dort gingen Einladungen an beliebige Adressen.** ``POST /accounts/<pk>/people/add/``
  mit ``email=victim@example.net`` lieferte 302, und der Postausgang hatte genau eine
  Mail: Betreff ``You've been invited!``, an ``victim@example.net``, **vom Absender der
  Installation**. Für die unbekannte Adresse wurden zusätzlich ein inaktives Nutzerkonto
  und eine Invitation angelegt. Der Audit nennt den Missbrauch „Spam und Phishing über
  den Absender der Installation".
* **Fremde Organisationen waren dicht** (403 aus ``AdminRequiredMixin``) — der Weg führt
  immer über die selbst angelegte. Das ist die Stelle, an der der Audit zu weit griff:
  nicht ``/accounts/<id>/people/add/`` für sich genommen ist das Loch, sondern die
  Kombination aus Anlegen und Einladen.
* **Anonym war keine der Routen erreichbar** (302 auf ``/accounts/login/``). Die Hürde
  ist trotzdem niedrig: ``/register/`` loggt sofort ein (``views/views.py``, Zeile
  1342), eine E-Mail-Bestätigung gibt es nicht.
* Der Paketpfad ``/invitations/<user_id>-<token>/`` war auch vorher schon 404, solange
  Kennung und Token nicht passen — er gehört aber zum selben Einladungsfluss.

Der Audit empfiehlt, „nur die tatsächlich genutzten Routen einzeln einzubinden". Die
Messung sagt: **keine** wird genutzt. Die zwölf Namen der beiden Includes kommen in
``*.py``, ``*.html``, ``*.rst`` und ``*.txt`` von ``xplanung_light/``, ``komserv/`` und
``docs/`` genau einmal vor — als Template-Dateiname, nicht als URL-Name. Login, Logout
und Passwort-Reset stammen aus ``xplanung_light.urls`` und liegen nur zufällig ebenfalls
unter ``/accounts/``. Also: beide Includes ersatzlos weg, und die beiden Wächter-Prüfungen
unten halten fest, dass dabei nichts mitgeht, was die Gemeinde braucht.
"""
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import NoReverseMatch, resolve, reverse

from captcha.models import CaptchaStore
from organizations.models import (
    Organization, OrganizationInvitation, OrganizationOwner, OrganizationUser,
)

from xplanung_light.models import AdministrativeOrganization

User = get_user_model()

# Die zwölf Namen, die die beiden Includes geliefert haben, mit je einem kwargs-Satz für
# reverse(). Ein Name, der nach dem Entfernen noch auflöst, wäre ein zweiter eingebundener
# Pfad an anderer Stelle — genau das will diese Prüfung ausschließen.
PAKET_NAMEN = (
    ("organization_list", {}),
    ("organization_add", {}),
    ("organization_detail", {"organization_pk": 1}),
    ("organization_edit", {"organization_pk": 1}),
    ("organization_delete", {"organization_pk": 1}),
    ("organization_user_list", {"organization_pk": 1}),
    ("organization_user_add", {"organization_pk": 1}),
    ("organization_user_remind", {"organization_pk": 1, "user_pk": 1}),
    ("organization_user_detail", {"organization_pk": 1, "user_pk": 1}),
    ("organization_user_edit", {"organization_pk": 1, "user_pk": 1}),
    ("organization_user_delete", {"organization_pk": 1, "user_pk": 1}),
    ("invitations_register", {"user_id": 1, "token": "xyz"}),
)

FREMDE_ADRESSE = "victim@example.net"


def captcha_felder():
    """Echter CaptchaStore-Eintrag; funktioniert unabhängig von CAPTCHA_TEST_MODE."""
    schluessel = CaptchaStore.generate_key()
    return {"captcha_0": schluessel,
            "captcha_1": CaptchaStore.objects.get(hashkey=schluessel).response}


class OrgaRoutenWegTests(TestCase):
    """Die beiden Routensätze des Pakets sind weg — für jede Person, in beide Richtungen."""

    def setUp(self):
        self.buerger = User.objects.create_user(username="buerger", password="pw12345!",
                                                email="buerger@example.org")
        # Eine Organisation, in der der Nutzer Admin ist. Das war vorher der Stand, den
        # er sich mit POST /accounts/add/ selbst verschaffte; hier direkt gebaut, damit
        # die Einladungsprüfung nicht von dem anderen Weg abhängt.
        self.eigene = Organization.objects.create(name="Eigene Orga", slug="eigene-orga")
        self.orga_nutzer = OrganizationUser.objects.create(
            user=self.buerger, organization=self.eigene, is_admin=True)
        OrganizationOwner.objects.create(organization=self.eigene,
                                         organization_user=self.orga_nutzer)
        self.fremde = Organization.objects.create(name="Fremde Orga", slug="fremde-orga")
        # Für die Wächter-Prüfung unten: die Organisationsform, mit der die App selbst
        # arbeitet (eigenes Modell, nicht das des Pakets).
        self.verwaltungs_orga = AdministrativeOrganization.objects.create(
            name="Träger-Gemeinde")

    # --------------------------------------------------------------- die Sperre

    def test_organisation_anlegen_ist_keine_route_mehr(self):
        """
        Was wird geprüft: GET und POST auf ``/accounts/add/`` mit einer angemeldeten
        Person ohne jede Rolle.
        Warum: Vorher 200 und 302 — die Organisation stand in der Bank und die
            anlegende Person war dank ``OrganizationAddForm`` sogleich deren Eignerin.
            Von dort aus war der Einladungsweg offen.
        Erwartung: Beide Anfragen 404, und es entsteht keine Organisation.
        """
        self.client.force_login(self.buerger)
        self.assertEqual(self.client.get("/accounts/add/").status_code, 404)
        antwort = self.client.post("/accounts/add/", data={
            "name": "Spelunke", "slug": "spelunke", "email": "buerger@example.org"})
        self.assertEqual(antwort.status_code, 404)
        self.assertFalse(Organization.objects.filter(slug="spelunke").exists(),
                         "die Organisation wurde trotz entfernter Route angelegt")

    def test_einladung_fremder_adresse_ist_keine_route_mehr(self):
        """
        Was wird geprüft: GET und POST auf ``/accounts/<pk>/people/add/`` in der
        Organisation, in der die Person Admin ist — an eine fremde Adresse.
        Warum: Vorher 200 und 302 mit einer Mail „You've been invited!" an
            victim@example.net, versandt vom Absender der Installation, dazu ein
            inaktives Nutzerkonto und eine Invitation für die fremde Adresse.
        Erwartung: Beide Anfragen 404; kein Mail im Postausgang; kein Nutzerkonto und
            keine Invitation für die fremde Adresse.
        """
        self.client.force_login(self.buerger)
        url = "/accounts/%d/people/add/" % self.eigene.pk
        self.assertEqual(self.client.get(url).status_code, 404)
        antwort = self.client.post(url, data={"email": FREMDE_ADRESSE})
        self.assertEqual(antwort.status_code, 404)
        self.assertEqual(list(mail.outbox), [], "Einladungsmail ging trotzdem raus")
        self.assertFalse(User.objects.filter(email__iexact=FREMDE_ADRESSE).exists())
        # Die Invitation trägt die Adresse im Feld invitee_identifier (ein Nutzerkonto
        # gibt es für sie noch nicht) — deshalb hier nicht nach email fragen.
        self.assertFalse(OrganizationInvitation.objects.filter(
            invitee_identifier__iexact=FREMDE_ADRESSE).exists())

    def test_anonymer_bekommt_404_statt_login_umweg(self):
        """
        Was wird geprüft: die vier Routen ohne Anmeldung.
        Warum: Vorher leitete das auf ``/accounts/login/`` um — die Anmeldung ist durch
            ``/register/`` aber eine Minute Arbeit, also war das keine echte Hürde.
        Erwartung: 404, weil die Routen nicht mehr existieren; kein Umweg über Login.
        """
        for pfad in ("/accounts/", "/accounts/add/",
                     "/accounts/%d/people/add/" % self.eigene.pk,
                     "/invitations/1-xyz/"):
            antwort = self.client.get(pfad)
            self.assertEqual(antwort.status_code, 404, pfad)
            self.assertNotIn("/accounts/login/", str(antwort.get("Location") or ""))

    def test_zwoelf_namen_der_paket_routen_loesen_nicht_mehr_auf(self):
        """
        Was wird geprüft: ``reverse()`` für alle zwölf Namen der beiden Includes.
        Warum: Ein Name, der weiter auflöst, bedeutet, dass der Routensatz noch hängt —
            nur an einer anderen Stelle, die dieser Zweig nicht gesehen hätte.
        Erwartung: ``NoReverseMatch`` für jeden einzelnen Namen.
        """
        for name, kwargs in PAKET_NAMEN:
            with self.subTest(name=name):
                with self.assertRaises(NoReverseMatch):
                    reverse(name, kwargs=kwargs)

    def test_neu_registrierte_person_laeuft_ins_leere(self):
        """
        Was wird geprüft: die Kette des Audits von vorn — registrieren (loggt sofort ein),
        dann Organisationsanlage und Einladung.
        Warum: Der Audit nennt als Voraussetzung „Registrierung loggt sofort ein, keine
            E-Mail-Bestätigung". Die Kette ist der reale Angriffsweg, nicht die einzelne
            Route.
        Erwartung: Registrierung wie bisher (302, eingeloggt) — aber die beiden
            Organisationsanfragen laufen ins Leere, ohne Organisation und ohne Mail.
        """
        antwort = self.client.post(reverse("register"), {
            "username": "frisch", "email": "frisch@example.org",
            "password1": "Sup3r-geheim-pw!", "password2": "Sup3r-geheim-pw!",
            **captcha_felder()})
        # Seit der E-Mail-Verifikation (Audit-Punkt 6) loggt die Registrierung nicht mehr
        # ein. Der Angriffsweg bleibt für ein aktiviertes Konto geschlossen.
        self.assertEqual(antwort.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        mail.outbox.clear()  # die Aktivierungsmail der Registrierung zählt hier nicht
        nutzer = User.objects.get(username="frisch")
        nutzer.is_active = True
        nutzer.save()
        self.client.force_login(nutzer)
        self.assertEqual(self.client.get("/accounts/add/").status_code, 404)
        anlage = self.client.post("/accounts/add/", data={
            "name": "Frisch-orga", "slug": "frisch-orga", "email": "frisch@example.org"})
        self.assertEqual(anlage.status_code, 404)
        self.assertFalse(Organization.objects.filter(slug="frisch-orga").exists())
        self.assertEqual(list(mail.outbox), [])

    # ----------------------------------------------------------------- die Wächter

    def test_login_logout_und_passwort_reset_bleiben_erreichbar(self):
        """
        Was wird geprüft: die drei Pfade unter ``/accounts/``, die zum Projekt gehören.
        Warum: Sie liegen zufällig im selben Präfix wie das entfernte Include. Löste
            einer von ihnen danach nicht mehr auf, wäre die Anwendung ausgesperrt — und
            diese Prüfung wäre der einzige Hinweis darauf gewesen.
        Erwartung: Login und Passwort-Reset liefern 200, Logout leitet weiter, und die
            drei Pfade zeigen auf die Views aus ``xplanung_light.urls``.
        """
        for pfad, name in (("/accounts/login/", "login"),
                           ("/accounts/password_reset/", "password_reset")):
            self.assertEqual(resolve(pfad).view_name, name, pfad)
            self.assertEqual(self.client.get(pfad).status_code, 200, pfad)
        self.assertEqual(resolve("/accounts/logout/").view_name, "logout")
        self.client.force_login(self.buerger)
        self.assertEqual(self.client.post("/accounts/logout/").status_code, 302)

    def test_eigene_organisationsverwaltung_bleibt_arbeitbar(self):
        """
        Was wird geprüft: die Organisationsverwaltung der App und ihr Teil im Admin.
        Warum: Mit den Modellen von django-organizations arbeitet die Anwendung weiter
            (``AdministrativeOrganization`` erbt daraus). Entfernt werden durfte nur, was
            ``komserv/urls.py`` selbst eingehangen hatte.
        Erwartung: Für die Superperson sind Organisationsliste, -bearbeitung, die
            Nutzerpflege und das Admin-Interface erreichbar.
        """
        superperson = User.objects.create_superuser(
            username="verwaltung", password="pw12345!", email="v@example.org")
        self.client.force_login(superperson)
        for name, kwargs in (("organization-list", {}),
                             ("organization-update", {"pk": self.verwaltungs_orga.pk}),
                             ("organization-beteiligungen-list",
                              {"pk": self.verwaltungs_orga.pk}),
                             ("manage-organization-users-admin", {}),
                             ("admin:index", {}),
                             ("admin:xplanung_light_administrativeorganization_changelist", {})):
            with self.subTest(name=name):
                seite = self.client.get(reverse(name, kwargs=kwargs))
                self.assertEqual(seite.status_code, 200, name)
