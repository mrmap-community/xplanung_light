"""
Tests zur Sperre ausführbarer Link-Ziele in Rich-Text-Ausgaben (externer Audit
9.12.2026, Befund 3).

Der Rich-Text-Editor legt einen Verweis als Mark ``simple_link`` mit ``attrs.href`` in
das JSON-Feld ``beschreibung``. Dieses Feld wird bei der Formularprüfung nicht auf
Verweise geprüft, und die Vorlage ``richtext/marks/simple_link.html`` des Pakets
``formset`` setzte den Wortlaut unverändert in das ``href``-Attribut. Gemessen in
dieser Arbeitsumgebung, bevor irgendetwas geändert war:

* ``feld.clean()`` ließ ``javascript:alert(document.cookie)`` durch — sowohl als
  Zeichenkette als auch als Wörterbuch.
* Der Prüfer hatte die Kette durch das öffentliche Formular ausdrücklich offengelassen.
  Sie bringt den Schaden: CSRF-Token von der offenen Beitragsseite geholt, JSON-POST
  mit AJAX-Header, ohne Anmeldung — der Beitrag wurde gespeichert (200) und die Seiten
  der Sachbearbeitung lieferten wörtlich
  ``<a href="javascript:alert(document.cookie)">Bitte um Pruefung.</a>``
  (``beteiligungbeitrag-detail`` und ``beitragstellungnahme-list``). Ein Klick der
  Sachbearbeitung führt das Skript in ihrer angemeldeten Sitzung aus.
* Dasselbe gilt für den Verfahrenstext der Gemeinde: er hängt im **offenen**
  Beitragsformular (``beteiligungbeitrag_form.html``), braucht also keinen Beitrag.
* Ein Ausbruch aus dem Attribut war nicht möglich — die Vorlage gibt den Wert über
  ``{{ attrs.href }}`` aus, Djangos Autoescape flüchtet das Anführungszeichen
  (gemessen: ``x" onclick="alert(1)"`` wurde zu ``href="x&quot; onclick=&quot;…``).
  Der Prüfer hatte das richtig festgehalten; offen blieb allein das Schema.

Erwartet wird deshalb: Nur ``http``, ``https`` und ``mailto`` erreichen die Ausgabe,
und zwar an **beiden** Ausgabewegen — HTML über die eigen übersteuerte Vorlage und den
Filter aus ``templatetags/xplanung_links.py``, der PDF-Bericht über
``helper/pdf_bericht.py``. Beide teilen sich die Liste in ``helper/links.py``. Der
Text des Marks bleibt lesbar, nur der Anker entfällt; ein Ersatzwert wie ``#`` wäre
falsch (der Bericht brannte genau daran, siehe die Tests dazu).
"""
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import GEOSGeometry
from django.template import Context, Template
from django.template.loader import get_template
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from captcha.models import CaptchaStore

from xplanung_light.helper import pdf_bericht
from xplanung_light.helper.links import ERLAUBTE_LINK_SCHEMATA, erlaubte_url
from xplanung_light.models import (
    AdministrativeOrganization, AdminOrgaUser, BPlan, BPlanBeteiligung,
    BPlanBeteiligungBeitrag,
)
from xplanung_light.templatetags.xplanung_links import erlaubte_url_filter

User = get_user_model()

VERWEIS_BOESARTIG = "javascript:alert(document.cookie)"
VERWEIS_ERLAUBT = "https://example.org/rathaus.pdf"
TEXT = "Bitte um Pruefung."

# Verweise, die durch müssen, und solche, die nicht — mit den Schreibweisen, die eine
# bloße Verbotsliste umgangen hätte (Großschreibung, Leerraum, protocolrelativ, data:).
ERLAUBT = (
    "https://example.org/rathaus.pdf",
    "http://example.org",
    "HTTPS://Example.ORG/x",
    "mailto:buerger@example.org",
)
VERBOTEN = (
    "javascript:alert(document.cookie)",
    "JaVaScRiPt:alert(1)",
    "  javascript:alert(1)",
    "java\nscript:alert(1)",
    "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
    "vbscript:msgbox(1)",
    "//example.org/protokollrelativ",
    "/nur/pfad",
    "example.org/ohne_schema",
    "ftp://example.org/daten",
    "file:///etc/passwd",
)


def dokument_mit_verweis(verweis, typ="simple_link"):
    """Ein Dokument, wie der Editor es schreibt: Absatz, Textknoten, Link-Mark."""
    return {"type": "doc", "content": [{
        "type": "paragraph",
        "content": [{
            "type": "text", "text": TEXT,
            "marks": [{"type": typ, "attrs": {"href": verweis}}],
        }],
    }]}


def rich_text_ausgabe(beschreibung):
    """Rendert wie die Templates der Anwendung: über {% render_richtext %}."""
    return Template("{% load richtext %}{% render_richtext dokument %}").render(
        Context({"dokument": beschreibung}))


class ErlaubnislisteTests(SimpleTestCase):
    """Die Liste selbst: was durchdarf und was nicht, und ob beide Auswege sie teilen."""

    def test_erlaubte_url_laesst_nur_http_https_und_mailto(self):
        """
        Was wird geprüft: Welche Schemata ``erlaubte_url()`` durchlässt.
        Warum: Eine Verbotsliste wäre nichts wert — ``data:``, ``vbscript:``,
            ``blob:`` und weiteres lässt sich nicht vollständig aufzählen.
        Erwartung: Die vier erlaubten Verweise kommen ungeflüchtet zurück, alle
            verbotenen als ``None``, und zwar auch in verdeckender Schreibweise.
        """
        for verweis in ERLAUBT:
            self.assertEqual(erlaubte_url(verweis), verweis.strip(), verweis)
        for verweis in VERBOTEN:
            self.assertIsNone(erlaubte_url(verweis), verweis)

    def test_erlaubte_url_entfernt_leerraum_und_haelt_fremde_typen_aus(self):
        """
        Was wird geprüft: Leerraum um den Wert und Werte, die keine Zeichenketten sind.
        Warum: ``" https://x"`` liest der Browser als http-Ziel — die Prüfung würde
            es als unbekannt verwerfen und die Gemeinde verlöre einen gesunden Link.
            Für Zahlen und ``None`` darf die Vorlage nicht abstürzen.
        Erwartung: Ränder verschwinden vor dem Vergleich, ``None``, ``0``, leere
            Listen und leerer Text ergeben ``None``.
        """
        self.assertEqual(erlaubte_url("   https://example.org/a   "),
                         "https://example.org/a")
        self.assertEqual(erlaubte_url("\tmailto:a@example.org\n"),
                         "mailto:a@example.org")
        for wert in (None, "", "   ", 0, [], {}, 42):
            self.assertIsNone(erlaubte_url(wert), repr(wert))

    def test_filter_und_bericht_link_beteilen_sich_die_liste(self):
        """
        Was wird geprüft: Ob Template-Filter und PDF-Bericht an derselben Liste messen.
        Warum: Der eine Weg war saniert, der andere nicht — das ist genau die Form,
            in der ein Befund zurückkommt.
        Erwartung: Für jeden Probewert verwerfen beide gleich; der Filter flüchtet
            nicht (das Template tut es), der Bericht flüchtet für reportlab.
        """
        for verweis in list(ERLAUBT) + list(VERBOTEN) + [None, ""]:
            self.assertEqual(erlaubte_url_filter(verweis) == "",
                             pdf_bericht.bericht_link(verweis) is None, verweis)
        self.assertEqual(erlaubte_url_filter("https://example.org/a?x=1&y=2"),
                         "https://example.org/a?x=1&y=2")
        self.assertEqual(pdf_bericht.bericht_link("https://example.org/a?x=1&y=2"),
                         "https://example.org/a?x=1&amp;y=2")

    def test_beide_auswege_holen_dieselbe_liste(self):
        """
        Was wird geprüft: Ob Bericht und Filter auf dasselbe Objekt zeigen.
        Warum: Zwei Kopien der Liste laufen auseinander; dann gilt die Absprache nur
            für einen der beiden Ausgabewege.
        Erwartung: ``pdf_bericht.ERLAUBTE_LINK_SCHEMATA`` ist die Liste aus
            ``helper/links.py`` — dieselbe, die auch der Filter benutzt.
        """
        self.assertIs(pdf_bericht.ERLAUBTE_LINK_SCHEMATA, ERLAUBTE_LINK_SCHEMATA)
        self.assertEqual(sorted(ERLAUBTE_LINK_SCHEMATA),
                         sorted(("http://", "https://", "mailto:")))


class RichTextVorlageTests(SimpleTestCase):
    """Die Ausgabe: was aus einem Mark mit ``href`` in der Seite wird."""

    def test_eigene_vorlage_uebersteuert_die_paketvorlage(self):
        """
        Was wird geprüft: Welche ``richtext/marks/simple_link.html`` tatsächlich lädt.
        Warum: Die Sperre sitzt in einer eigenen Fassung dieser Vorlage. Liegt sie am
            falschen Ort oder rutscht ``formset`` in ``INSTALLED_APPS`` vor
            ``xplanung_light``, greift still die Paketvorlage — alle übrigen Tests
            wären grün, die Seite aber verwundbar.
        Erwartung: Die Datei der App, nicht die des Pakets.
        """
        vorlage = get_template("richtext/marks/simple_link.html")
        ortsangabe = vorlage.origin.name.replace("\\", "/")
        self.assertTrue(ortsangabe.endswith("xplanung_light/templates/richtext/marks/simple_link.html"),
                        ortsangabe)
        self.assertNotIn("site-packages", ortsangabe)

    def test_ausfuehrbarer_verweis_ohne_anker_mit_text(self):
        """
        Was wird geprüft: Ein ``javascript:``-Verweis im Link-Mark, als Wörterbuch und
        als Zeichenkette (beides kommt in den Feldern vor).
        Warum: Der gemessene Angriffsfall; die Sachbearbeitung liest den Beitragstext.
        Erwartung: Kein ``href``-Attribut, kein ``javascript:`` in der Ausgabe, der
            Wortlaut des Textes bleibt lesbar.
        """
        for dokument in (dokument_mit_verweis(VERWEIS_BOESARTIG),
                         json.dumps(dokument_mit_verweis(VERWEIS_BOESARTIG))):
            ausgabe = rich_text_ausgabe(dokument)
            self.assertNotIn("javascript:", ausgabe)
            self.assertNotIn("href=", ausgabe)
            self.assertIn(TEXT, ausgabe)

    def test_eingebetteter_verweis_ohne_anker(self):
        """
        Was wird geprüft: ``data:text/html`` — der zweite gern genommene Ausführungs-
        weg, den eine Verbotsliste leicht vergisst.
        Warum: Erlaubt wäre hier höchstens ``data:image``; das wäre eine Verbotsliste
            mit Fußnote statt einer Erlaubnisliste.
        Erwartung: Wie beim ``javascript:``-Verweis: Text ohne Anker.
        """
        ausgabe = rich_text_ausgabe(dokument_mit_verweis(
            "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg=="))
        self.assertNotIn("href=", ausgabe)
        self.assertIn(TEXT, ausgabe)

    def test_erlaubte_verweise_bleiben_anklickbar(self):
        """
        Was wird geprüft: Gesunde Verweise aus dem Editor.
        Warum: Die Sperre darf Gemeinde und Öffentlichkeit nicht die Verweise kosten —
            der Verfahrenstext verweist üblicherweise auf Satzungen und Formulare.
        Erwartung: ``href`` mit dem unveränderten Ziel, Text unverändert.
        """
        for verweis in ("https://example.org/rathaus.pdf",
                        "http://example.org",
                        "mailto:buerger@example.org"):
            ausgabe = rich_text_ausgabe(dokument_mit_verweis(verweis))
            self.assertIn('<a href="%s">%s</a>' % (verweis, TEXT), ausgabe, verweis)

    def test_anfuehrungszeichen_im_erlaubten_verweis_bleiben_im_attribut(self):
        """
        Was wird geprüft: Ein erlaubtes Ziel mit Anführungszeichen und Attributtext.
        Warum: Der gemessene Ausbruch des PDF-Berichts; hier muss das Autoescape des
            Templates greifen, **einmal**. Der Filter darf nicht vormaskieren, sonst
            stünde die doppelte Flucht in der Seite.
        Erwartung: Das Anführungszeichen erscheint als ``&quot;``, kein eigenes
            ``onclick``-Attribut, kein ``&amp;quot;``.
        """
        ausgabe = rich_text_ausgabe(dokument_mit_verweis(
            'https://example.org/x" onclick="alert(1)'))
        self.assertIn("&quot;", ausgabe)
        self.assertNotIn(' onclick="alert(1)"', ausgabe)
        self.assertNotIn("&amp;quot;", ausgabe)

    def test_leerer_verweis_setzt_keinen_anker_und_kein_ersatzziel(self):
        """
        Was wird geprüft: Ein Link-Mark ohne ``href``, mit leerem und mit fehlendem
        ``attrs``-Wörterbuch.
        Warum: Das Paket prüft die Mark-Eigenschaften nicht; ein Ersatzwert wie ``#``
            wäre ein Blindziel (im Bericht warf er beim Schreiben ``ValueError``).
        Erwartung: Kein ``href`` in der Ausgabe, Text bleibt, kein leerer Anker.
        """
        for attrs in ({}, {"href": ""}, {"href": None}, None):
            dokument = dokument_mit_verweis("https://example.org/ok")
            dokument["content"][0]["content"][0]["marks"][0]["attrs"] = attrs
            ausgabe = rich_text_ausgabe(dokument)
            self.assertNotIn("href=", ausgabe, repr(attrs))
            self.assertNotIn('href=""', ausgabe, repr(attrs))
            self.assertIn(TEXT, ausgabe)


class RichTextLinkEndeZuEndeTests(TestCase):
    """Der Weg des Prüfers zu Ende gefahren: anonymes Formular bis Sachbearbeitung."""

    def setUp(self):
        polygon = GEOSGeometry("POLYGON((0 0, 0 1, 1 1, 1 0, 0 0))")
        heute = timezone.now().date()
        gemeinde = AdministrativeOrganization.objects.create(name="Gemeinde Schilda")
        self.sachbearbeiter = User.objects.create_superuser(
            username="sachbearbeitung", password="pw12345!", email="s@example.org")
        AdminOrgaUser.objects.create(organization=gemeinde, user=self.sachbearbeiter,
                                     is_admin=True)
        self.bplan = BPlan.objects.create(name="BPlan Richtext", geltungsbereich=polygon)
        self.bplan.gemeinde.add(gemeinde)
        self.beteiligung = BPlanBeteiligung.objects.create(
            bplan=self.bplan, typ=1000, allow_online_beitrag=True,
            bekanntmachung_datum=heute, start_datum=heute,
            end_datum=heute + timedelta(days=30))
        self.heute = str(heute)

    # --------------------------------------------------------------- formularweg

    def _captcha(self):
        """Echter CaptchaStore-Eintrag; er wird bei der Prüfung verbraucht."""
        schluessel = CaptchaStore.generate_key()
        return {"consent": True, "captcha_0": schluessel,
                "captcha_1": CaptchaStore.objects.get(hashkey=schluessel).response}

    def _url_formular(self):
        return reverse("beteiligungbeitrag-create", kwargs={
            "plantyp": "bplan", "planid": self.bplan.id, "pk": self.beteiligung.id})

    def _beitrag_anonym_anlegen(self, verweis, titel):
        """
        Sendet das Beitragsformular wie ein Browser: CSRF-Token von der Formularseite,
        JSON-Leib und AJAX-Header, ohne Anmeldung. Das ist der Weg, den der Prüfer
        nicht gegangen ist.
        """
        browser = Client(enforce_csrf_checks=True)
        seite = browser.get(self._url_formular())
        token = seite.cookies["csrftoken"].value if "csrftoken" in seite.cookies else None
        koerper = {"formset_data": {
            "bplan_beteiligung": {"id": self.beteiligung.id},
            "beitrag": [{
                "beitrag": {
                    "name": "Erika Mustermann", "email": "erika@example.com",
                    "titel": titel, "beschreibung": dokument_mit_verweis(verweis),
                    "typ": "1000", "eingangsdatum": self.heute,
                },
                "attachments": [],
            }],
            "captcha": self._captcha(),
        }}
        ansicht = {"content_type": "application/json",
                   "HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
        if token:
            ansicht["HTTP_X_CSRFTOKEN"] = token
        antwort = browser.post(self._url_formular(), data=json.dumps(koerper), **ansicht)
        self.assertEqual(antwort.status_code, 200, antwort.content[:300])
        return BPlanBeteiligungBeitrag.objects.get(titel=titel)

    def _seiten_der_sachbearbeitung(self, beitrag):
        grund = {"plantyp": "bplan", "planid": self.bplan.id,
                 "beteiligungid": self.beteiligung.id}
        return [reverse("beteiligungbeitrag-detail", kwargs={**grund, "pk": beitrag.id}),
                reverse("beitragstellungnahme-list",
                        kwargs={**grund, "beitragid": beitrag.id})]

    # ------------------------------------------------------------------ faelle

    def test_anonym_eingestellter_javascript_verweis_er_scheint_nicht_als_anker(self):
        """
        Was wird geprüft: Der volle Angriffsfall — anonymes Beitragsformular mit einem
        ``javascript:``-Verweis im Rich-Text, dann die beiden Seiten, auf denen die
        Sachbearbeitung den Beitragstext liest.
        Warum: Der Prüfer hatte das Feld isoliert geprüft und die Kette offengelassen.
            Gemessen vor dem Eingriff: Beitrag gespeichert, auf beiden Seiten
            ``<a href="javascript:alert(document.cookie)">``. Die Sachbearbeitung ist
            angemeldet, ein Klick führt das Skript in ihrer Sitzung aus.
        Erwartung: Beide Seiten liefern 200, der Beitragstext ist lesbar, aber es gibt
            kein ``javascript:`` und keinen Anker.
        """
        beitrag = self._beitrag_anonym_anlegen(VERWEIS_BOESARTIG, "Einwand mit Verweis")
        self.assertIn("javascript:", json.dumps(beitrag.beschreibung))
        self.client.force_login(self.sachbearbeiter)
        for url in self._seiten_der_sachbearbeitung(beitrag):
            seite = self.client.get(url)
            text = seite.content.decode("utf-8")
            self.assertEqual(seite.status_code, 200, url)
            self.assertIn(TEXT, text)
            self.assertNotIn("javascript:", text, url)
            # derselbe Absatz mit gesundem Ziel sähe aus wie <a href="…">Text</a> —
            # hier muss der bloße Text stehen, auch ohne Ersatzwert im Anker
            self.assertIn("<a>%s</a>" % TEXT, text, url)

    def test_erlaubter_verweis_er_reicht_bis_auf_die_sachbearbeitungsseite(self):
        """
        Was wird geprüft: Gesunder Gegenbeweis auf demselben Weg.
        Warum: Eine Sperre, die auch die gesunden Verweise schluckt, wäre für die
            Gemeinde ein Rückschritt — der Verfahrenstext verweist auf Formulare.
        Erwartung: Der Anker steht unverändert in der Seite der Sachbearbeitung.
        """
        beitrag = self._beitrag_anonym_anlegen(VERWEIS_ERLAUBT, "Einwand mit Anlage")
        self.client.force_login(self.sachbearbeiter)
        for url in self._seiten_der_sachbearbeitung(beitrag):
            seite = self.client.get(url)
            self.assertEqual(seite.status_code, 200, url)
            self.assertIn('<a href="%s">' % VERWEIS_ERLAUBT,
                          seite.content.decode("utf-8"), url)

    def test_verfahrenstext_der_gemeinde_im_offenen_formular(self):
        """
        Was wird geprüft: Der Verfahrenstext der Gemeinde im offenen Beitragsformular.
        Warum: Diese Ausgabe braucht keinen Beitrag — sie steht für jede und jeden
            offen erreichbar in der Seite (``beteiligungbeitrag_form.html``).
        Erwartung: Die Seite bleibt 200, der Text bleibt lesbar, der ausführbare
            Verweis wird kein Anker; ein erlaubter Verweis bleibt erhalten.
        """
        url = self._url_formular()
        for verweis, erwartet in ((VERWEIS_BOESARTIG, False), (VERWEIS_ERLAUBT, True)):
            with self.subTest(verweis=verweis):
                self.beteiligung.beschreibung = dokument_mit_verweis(verweis)
                self.beteiligung.save()
                seite = self.client.get(url)
                text = seite.content.decode("utf-8")
                self.assertEqual(seite.status_code, 200)
                self.assertIn(TEXT, text)
                self.assertEqual('<a href="%s">' % verweis in text, erwartet, verweis)
                if not erwartet:
                    self.assertIn("<a>%s</a>" % TEXT, text)
