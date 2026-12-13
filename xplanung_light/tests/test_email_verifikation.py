"""E-Mail-Verifikation bei der Registrierung (Audit-Punkt 6)."""
from unittest.mock import patch

from captcha.models import CaptchaStore
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from xplanung_light.helper.aktivierung import aktivierungs_token_generator

User = get_user_model()
PW = "Sup3r-geheim-pw!"


def captcha_felder():
    key = CaptchaStore.generate_key()
    return {"captcha_0": key, "captcha_1": CaptchaStore.objects.get(hashkey=key).response}


def registriere(client, username="frisch", email="frisch@example.org"):
    return client.post(reverse("register"), {
        "username": username, "email": email, "password1": PW, "password2": PW,
        **captcha_felder()})


class RegistrierungTests(TestCase):
    def test_konto_ist_inaktiv_und_nicht_angemeldet(self):
        antwort = registriere(self.client)
        self.assertEqual(antwort.status_code, 200)
        self.assertTemplateUsed(antwort, "registration/register_done.html")
        self.assertFalse(User.objects.get(username="frisch").is_active)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_aktivierungsmail_wird_an_die_adresse_gesendet(self):
        registriere(self.client)
        self.assertEqual(len(mail.outbox), 1)
        nachricht = mail.outbox[0]
        self.assertEqual(nachricht.to, ["frisch@example.org"])
        self.assertIn("/register/activate/", nachricht.body)
        self.assertIn("frisch", nachricht.body)
        # HTML-Variante vorhanden
        self.assertEqual(nachricht.alternatives[0][1], "text/html")
        self.assertIn("/register/activate/", nachricht.alternatives[0][0])

    def test_versandfehler_fuehrt_nicht_zu_500(self):
        with patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("smtp down")):
            antwort = registriere(self.client)
        self.assertEqual(antwort.status_code, 200)
        self.assertFalse(antwort.context["mail_gesendet"])
        self.assertContains(antwort, "nicht versendet")


class AktivierungTests(TestCase):
    def setUp(self):
        registriere(self.client)
        self.user = User.objects.get(username="frisch")
        self.uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        self.token = aktivierungs_token_generator.make_token(self.user)

    def url(self, uid=None, token=None):
        return reverse("register-activate", kwargs={"uidb64": uid or self.uid, "token": token or self.token})

    def test_link_aus_der_mail_aktiviert_das_konto(self):
        link = [z for z in mail.outbox[0].body.splitlines() if "/register/activate/" in z][0].strip()
        pfad = link[link.index("/register/"):]
        antwort = self.client.get(pfad)
        self.assertEqual(antwort.status_code, 200)
        self.assertTrue(antwort.context["validlink"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_aktivierung_loggt_nicht_ein(self):
        self.client.get(self.url())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_link_ist_nur_einmal_gueltig(self):
        self.client.get(self.url())
        zweiter = self.client.get(self.url())
        self.assertFalse(zweiter.context["validlink"])

    def test_ungueltiger_token(self):
        antwort = self.client.get(self.url(token="abc-123456789"))
        self.assertEqual(antwort.status_code, 200)
        self.assertFalse(antwort.context["validlink"])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_unbekannter_nutzer_und_kaputte_uid(self):
        for uid in [urlsafe_base64_encode(b"999999"), "!!", "x"]:
            with self.subTest(uid=uid):
                antwort = self.client.get(self.url(uid=uid))
                self.assertEqual(antwort.status_code, 200)
                self.assertFalse(antwort.context["validlink"])

    def test_passwort_reset_token_taugt_nicht_zur_aktivierung(self):
        token = default_token_generator.make_token(self.user)
        antwort = self.client.get(self.url(token=token))
        self.assertFalse(antwort.context["validlink"])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)


class LoginTests(TestCase):
    def test_inaktives_konto_bekommt_klare_meldung(self):
        registriere(self.client)
        antwort = self.client.post(reverse("login"), {"username": "frisch", "password": PW})
        self.assertEqual(antwort.status_code, 200)
        self.assertContains(antwort, "noch nicht aktiviert")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_falsches_passwort_verraet_nichts(self):
        registriere(self.client)
        antwort = self.client.post(reverse("login"), {"username": "frisch", "password": "falsch"})
        self.assertNotContains(antwort, "noch nicht aktiviert")

    def test_aktiviertes_konto_kann_sich_anmelden(self):
        registriere(self.client)
        user = User.objects.get(username="frisch")
        user.is_active = True
        user.save()
        antwort = self.client.post(reverse("login"), {"username": "frisch", "password": PW})
        self.assertEqual(antwort.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_bestehende_konten_sind_nicht_betroffen(self):
        User.objects.create_user("alt", "alt@example.org", PW)
        antwort = self.client.post(reverse("login"), {"username": "alt", "password": PW})
        self.assertEqual(antwort.status_code, 302)
