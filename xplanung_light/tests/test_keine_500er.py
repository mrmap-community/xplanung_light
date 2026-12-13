"""
Regressionstests: Anonyme Zugriffe und unbekannte IDs dürfen nie zu einem
500er führen, sondern liefern Login-Weiterleitung, 403 oder 404.
"""
import re
import uuid

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import URLResolver, get_resolver

User = get_user_model()


def _routen(patterns, prefix=""):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from _routen(p.url_patterns, prefix + str(p.pattern))
        else:
            yield prefix + str(p.pattern)


def _regex_route_fuellen(route):
    def ersetze(m):
        name, muster = m.group(1), m.group(2)
        if "bplan|fplan" in muster:
            return "bplan"
        if "0-9a-f" in muster or "generic" in name or "uuid" in name:
            return str(uuid.uuid4())
        if "\\d" in muster:
            return "999999"
        return "x"
    r = route.lstrip("^").rstrip("$")
    return re.sub(r"\(\?P<(\w+)>((?:[^()]|\([^()]*\))*)\)", ersetze, r)


def _route_fuellen(route):
    if "(?P" in route:
        return _regex_route_fuellen(route)
    r = re.sub(r"<int:\w+>", "999999", route)
    r = re.sub(r"<uuid:\w+>", str(uuid.uuid4()), r)
    return re.sub(r"<(?:\w+:)?\w+>", "x", r)


def alle_urls():
    urls = set()
    for route in _routen(get_resolver().url_patterns):
        url = _route_fuellen(route)
        urls.add("/" + url.lstrip("/"))
        # Regex-Routen gibt es für bplan und fplan
        if "/bplan/" in url:
            urls.add("/" + url.lstrip("/").replace("bplan", "fplan", 1))
    return sorted(urls)


class KeinServerFehlerTests(TestCase):
    """Crawlt alle Routen mit erfundenen IDs und prüft, dass nie 5xx zurückkommt."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("normal", "n@example.org", "pw12345678")
        cls.super = User.objects.create_superuser("super", "s@example.org", "pw12345678")

    def pruefe(self, client, name):
        fehler = []
        for url in alle_urls():
            for methode in ("get", "post"):
                antwort = getattr(client, methode)(url, {})
                if antwort.status_code >= 500:
                    fehler.append(f"{name} {methode.upper()} {url} -> {antwort.status_code}")
        self.assertEqual(fehler, [], "\n".join(fehler))

    def test_anonym(self):
        self.pruefe(Client(raise_request_exception=False), "anonym")

    def test_angemeldeter_nutzer_ohne_rolle(self):
        c = Client(raise_request_exception=False)
        c.force_login(self.user)
        self.pruefe(c, "nutzer")

    def test_superuser(self):
        c = Client(raise_request_exception=False)
        c.force_login(self.super)
        self.pruefe(c, "superuser")


class AnonymerZugriffTests(TestCase):
    def test_geschuetzte_seiten_leiten_zum_login(self):
        for url in ["/contact/", "/contact/create/", "/toebunit/",
                    "/toebunit/create/", "/organization/publishing/",
                    "/consentoption/create/"]:
            with self.subTest(url=url):
                antwort = self.client.get(url)
                self.assertEqual(antwort.status_code, 302, url)
                self.assertIn("login", antwort["Location"])


class ConsentOptionNichtSuperuserTests(TestCase):
    def test_create_liefert_403_statt_500(self):
        user = User.objects.create_user("normal", "n@example.org", "pw12345678")
        self.client.force_login(user)
        self.assertEqual(self.client.get("/consentoption/create/").status_code, 403)
        self.assertEqual(self.client.post("/consentoption/create/", {}).status_code, 403)


class UngueltigerResetLinkTests(TestCase):
    def test_ungueltiger_link_zeigt_hinweis(self):
        antwort = self.client.get("/accounts/reset/x/x/", follow=True)
        self.assertEqual(antwort.status_code, 200)
        self.assertContains(antwort, "Link ungültig")


class UnbekannteIdTests(TestCase):
    def test_unbekannte_organisation_liefert_404(self):
        for url in ["/organization/999999/ows/", "/organization/999999/childs_map/",
                    "/organization/999999/xplan/html/",
                    "/organization/999999/bauleitplanung/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_unbekannter_beitrag_liefert_404(self):
        for typ in ("bplan", "fplan"):
            url = f"/{typ}/999999/beteiligung/999999/beitrag/{uuid.uuid4()}/detail"
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_unbekannter_beitrag_authenticate_liefert_404(self):
        for typ in ("bplan", "fplan"):
            url = f"/{typ}/999999/beteiligung/999999/beitrag/{uuid.uuid4()}/authenticate"
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404, url)
