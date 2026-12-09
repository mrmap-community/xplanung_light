"""
Tests zur Flucht von Nutzertexten im PDF-Bericht der Beteiligungen (externer
Audit 9.12.2026, Befund 4).

Der Bericht in ``views/beteiligung.py`` setzt Felder von Beiträgen, Anhängen und
Plänen in Markup-Strings für reportlabs ``Paragraph``. reportlab interpretiert
dieses Markup. Gemessen mit reportlab 5.1.0 in dieser Arbeitsumgebung, bevor
irgendetwas geändert war:

* Beitragstitel ``Einwand <b>wichtig`` (unbalanciert) — die PDF-Route endete mit
  ``ValueError``, produktiv also mit einer 500. Beiträge sind anonym möglich; ein
  einziger vergifteter Beitrag genügt, um den Beteiligungsbericht der Gemeinde
  unbrauchbar zu machen, auch für die übrigen Beiträge des Verfahrens. Dasselbe für
  den Anhangsnamen, die E-Mail-Adresse und den Planamen.
* Ausgewogenes Markup (``<b>wichtig</b>``) wurde still schluckend als Auszeichnung
  gesetzt — fremdgesteuerte Auszeichnung in einem behördlichen PDF.
* Ein Link-Verweis mit Anführungszeichen brach aus dem ``href``-Wert aus: aus
  ``p" ><img src="http://127.0.0.1:9/b.png"`` wurde
  ``<a href="p" ><img src="http://127.0.0.1:9/b.png"" color="blue">…``; reportlab
  holt fremde Bilder beim Bauen des Berichts, ``javascript:`` und ``data:``
  gelangten unverändert in das Link-Ziel.

Geprüft wird an zwei Stellen: am Helfer in ``helper/pdf_bericht.py`` (dort sitzt
die Ursache) und an der PDF-Route (der Bericht darf an keinem dieser Werte
zerbrechen). Über die Bytes des PDFs wird nichts geprüft — reportlab schreibt die
Seiten komprimiert (gemessen: vier ``FlateDecode``-Ströme, der Wortlaut ist dort
nicht ohne Weiteres zu lesen). Dass die Flucht unauffällige Texte unversehrt lässt,
zeigt stattdessen ``Paragraph.getPlainText()``, und zwar verlustfrei.
"""
import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import GEOSGeometry
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table

from xplanung_light.helper.pdf_bericht import (
    ERLAUBTE_LINK_SCHEMATA, bericht_link, bericht_text,
)
from xplanung_light.models import (
    AdministrativeOrganization, AdminOrgaUser, BPlan, BPlanBeteiligung,
    BPlanBeteiligungBeitrag, BPlanBeteiligungBeitragAnhang, BPlanBeitragStellungnahme,
    FPlan, FPlanBeteiligung, FPlanBeitragStellungnahme, FPlanBeteiligungBeitrag,
)
from xplanung_light.views.beteiligung import TipTapNode, TipTapToReportLab

User = get_user_model()

STIL = ParagraphStyle(name="pruefstil", fontSize=9)

TEXT_PROBEN = (
    "Ganz normaler Titel",
    "Einwand <b>wichtig",                    # offener Fett-Bereich: warf ValueError
    "Einwand <b>wichtig</b>",                # ausgewogen: wurde als Auszeichnung gesetzt
    'Zitat "hinten" und \'vorn\'',
    "Ampel & Zierde",
    '<img src="http://127.0.0.1:9/b.png">',
    '<link href="http://127.0.0.1:9/x" color="red">',
    "a<b>@example.com",
    "foto&<b>.jpg",
)

BESCHREIBUNG = {
    "type": "doc",
    "content": [{"type": "paragraph",
                 "content": [{"type": "text", "text": "Text des Einwands."}]}],
}


def absatz_mit_verweis(text, verweis):
    """Knotenfolge eines TipTap-Absatzes mit einem Link-Mark, wie der Editor sie liefert."""
    doc = {
        "type": "doc",
        "content": [{
            "type": "paragraph",
            "content": [{
                "type": "text", "text": text,
                "marks": [{"type": "link", "attrs": {"href": verweis}}],
            }],
        }],
    }
    return TipTapNode.model_validate(doc).content[0].content


def baue_absatz(markup):
    """
    Zeichnet einen Absatz in ein PDF, so wie der Bericht es tut.

    Der Unterschied zum bloßen Bauen des Paragraphen ist entscheidend: Link-Ziele
    löst reportlab erst beim **Schreiben** des Dokuments auf. Ein Kaputt, das von
    einem unzulässigen Ziel handelt, zeigt sich also frühestens hier.
    """
    puffer = io.BytesIO()
    zeichenflaeche = Canvas(puffer, pagesize=(200, 600))
    absatz = Paragraph(markup, STIL)
    absatz.wrap(160, 500)
    absatz.drawOn(zeichenflaeche, 10, 500)
    zeichenflaeche.showPage()
    zeichenflaeche.save()
    return puffer.getvalue()


class FluchtHelferTests(SimpleTestCase):
    """Die beiden Funktionen aus helper/pdf_bericht.py."""

    def test_bericht_text_laesst_jeden_text_als_wortlaut_lesen(self):
        """
        Was wird geprüft:
            Jede Textprobe geht durch bericht_text und wird von reportlab zu
            derselben Zeichenkette zurückgeführt (Paragraph.getPlainText()).

        Warum:
            Die Flucht muss zweierlei leisten: Markup-Zeichen entwaffnen und
            unauffällige Titel, Namen und Adressen unversehrt lassen. Das Zweite ist
            das Teurere — eine Flucht, die Zeichen schluckt, würde Berichte
            verstümmeln, und niemand sähe es, weil die Seiten komprimiert sind.

        Erwartung:
            reportlab nimmt jede gefluchtete Zeichenkette an, und getPlainText()
            liefert den Ausgangstext wortgleich. Dazu: None wird zu "", Zahlen zu Text.
        """
        for roh in TEXT_PROBEN:
            with self.subTest(text=roh):
                absatz = Paragraph(bericht_text(roh), STIL)
                absatz.wrap(120, 400)
                self.assertEqual(absatz.getPlainText(), roh)
        self.assertEqual(bericht_text(None), "")
        self.assertEqual(bericht_text(1234), "1234")

    def test_reportlab_verwirft_den_ungefluchteten_titel(self):
        """
        Was wird geprüft:
            reportlab nimmt denselben Titel ohne Flucht nicht an.

        Warum:
            Das ist die Voraussetzung des ganzen Zweigs und die Messgröße des Befunds:
            Der Titel mit offenem <b>-Bereich wirft schon beim Bauen des Paragraphen,
            nicht erst beim Zeichnen. Würde reportlab unbalanciertes Markup einmal
            verzeihen, fällt diese Prüfung um — dann ist der Helfer überflüssig und
            gehört entfernt, die Prüfung aber nicht stillgeschaltet.

        Erwartung:
            ValueError für den rohen Titel, kein Fehler für den gefluchteten.
        """
        with self.assertRaises(ValueError):
            Paragraph("Einwand <b>wichtig", STIL)
        Paragraph(bericht_text("Einwand <b>wichtig"), STIL)

    def test_bericht_link_laesst_nur_erlaubte_schemata_durch(self):
        """
        Was wird geprüft:
            bericht_link über erlaubte und verbotene Verweise, auch in verdeckender
            Schreibweise.

        Warum:
            Der Verweis kommt aus dem Rich-Text-Editor. Ein PDF liegt als Datei bei
            der Gemeinde und wird am Bildschirm gelesen: ein ausführbares oder
            eingebettetes Ziel (javascript:, data:) und ein protocolrelativer Verweis,
            der den Präfixvergleich umgeht, gehören nicht in ein Link-Ziel.

        Erwartung:
            http, https und mailto bleiben erhalten (Groß-/Kleinschreibung und
            führender Leerraum gleichgültig), alles andere wird None — die
            Aufrufstelle lässt dann den Anker weg.
        """
        self.assertEqual(sorted(ERLAUBTE_LINK_SCHEMATA),
                         ["http://", "https://", "mailto:"])
        erlaubt = ("https://example.org/beteiligung", "HTTP://Example.ORG/x",
                   "mailto:info@example.org", "  https://example.org/  ")
        verboten = ("javascript:alert(1)", "JaVaScRiPt:alert(1)", "java\nscript:alert(1)",
                    "data:text/html;base64,PC9>", "file:///etc/passwd",
                    "vbscript:msgbox(1)", "//127.0.0.1:9/sld", "about:blank",
                    "http:/example.org", "#", "", None, 0)
        for verweis in erlaubt:
            with self.subTest(verweis=verweis):
                self.assertTrue(
                    bericht_link(verweis).lower().startswith(ERLAUBTE_LINK_SCHEMATA),
                    bericht_link(verweis))
        for verweis in verboten:
            with self.subTest(verweis=verweis):
                self.assertIsNone(bericht_link(verweis))

    def test_bericht_link_flieht_anfuehrungszeichen_im_verweis(self):
        """
        Was wird geprüft:
            Ein erlaubter Verweis, der ein Anführungszeichen und einen Attributtext
            enthält.

        Warum:
            Der Wert landet in einem href-Attribut. Gemessen brach ein Verweis mit
            Anführungszeichen aus und setzte eigene Tags und Attribute: aus
            ``p" ><img src="http://127.0.0.1:9/b.png"`` wurde ein Bild-Tag im Bericht,
            das reportlab beim Bauen geladen hätte.

        Erwartung:
            Kein rohes Anführungszeichen im Ergebnis, kein img-Tag, die Adresse bleibt
            lesbar und reportlab nimmt die Anlagenzeile mit dem Wert an.
        """
        gefluchtet = bericht_link('https://example.org/?a=" onclick="x')
        self.assertNotIn('"', gefluchtet)
        self.assertIn("&quot;", gefluchtet)
        self.assertNotIn("<img", gefluchtet.lower())
        self.assertIn("example.org", gefluchtet)
        Paragraph('<link href="%s" color="blue">Anlagenzeile</link>' % gefluchtet, STIL)

    def test_einfache_tabellenzellen_parsen_kein_markup(self):
        """
        Was wird geprüft:
            Zeichenketten in reportlab-Table-Zellen, mit Markup und mit unbalanciertem
            Markup.

        Warum:
            Nur weil ein Wert in den Bericht geht, ist er kein Markup-Ausgangspunkt.
            Die E-Mail-Adresse steht in der Beitragstabelle als einfache
            Zeichenketten-Zelle und wird deshalb bewusst nicht geflochten: Diese
            Prüfung hält fest, dass reportlab sie als Wortlaut zeichnet — wer dort
            trotzdem fluchtet, lässt die Gemeinde &lt; im Bericht lesen.

        Erwartung:
            Kein Fehler beim Bauen und Zeichnen.
        """
        for zelle in ("A <b>c", "A <b c", 'A <img src="http://127.0.0.1:9/b.png"> c',
                      "A &amp; B"):
            with self.subTest(zelle=zelle):
                tabelle = Table([[zelle]])
                tabelle.wrap(200, 200)
                tabelle.drawOn(Canvas(io.BytesIO(), pagesize=(300, 400)), 10, 300)


class UmwandlungsTests(SimpleTestCase):
    """Der TipTap-Umwandler: was kommt bei reportlab an, wenn der Editor mitliest?"""

    def _ergebnis(self, text, verweis):
        return TipTapToReportLab()._get_styled_text(absatz_mit_verweis(text, verweis))

    def test_verweis_bricht_nicht_aus_dem_href_wert_aus(self):
        """
        Was wird geprüft:
            Der Umwandler mit Link-Marks: Ausbruchsversuch, javascript:-Ziel,
            data:-Ziel, protocolrelatives Ziel, fehlender Verweis und ein
            unauffälliger Verweis.

        Warum:
            Die Marks des Editors sind Nutzereingabe. Der gemessene Ausgabewert für
            den Ausbruchsversuch war
            ``<a href="p" ><img src="http://127.0.0.1:9/b.png"" color="blue">…`` —
            reportlab hätte das Bild während des Berichtsbaues geholt.

        Erwartung:
            Für die feindlichen Verweise entsteht gar kein Anker mehr, kein img-Tag
            und kein zweites color-Attribut; der unauffällige Verweis bleibt erhalten,
            sein kaufmännisches Und aber geflochten.
        """
        ergebnis = self._ergebnis("Stellungnahme", 'p" ><img src="http://127.0.0.1:9/b.png"')
        self.assertNotIn("<a href", ergebnis)
        self.assertNotIn("<img", ergebnis.lower())
        self.assertNotIn('color="red"', ergebnis)
        self.assertIn("Stellungnahme", ergebnis)

        for verweis in ("javascript:alert(1)", "data:text/html,<b>", "//127.0.0.1:9/x",
                        "#", None):
            with self.subTest(verweis=verweis):
                self.assertNotIn("<a href", self._ergebnis("Text", verweis))

        self.assertIn('href="https://example.org/a?b=1&amp;c=2"',
                      self._ergebnis("Text", "https://example.org/a?b=1&c=2"))

    def test_abgelehnter_verweis_laesst_sich_zu_einem_pdf_verarbeiten(self):
        """
        Was wird geprüft:
            Die Absätze der feindlichen Verweise werden gezeichnet und das PDF
            geschrieben; derselbe Weg mit einem Anker auf "#" dagegen wirft.

        Warum:
            Die erste Fassung des Helfers setzte als Ausweichwert "#". reportlab liest
            "#" als Ziel innerhalb des Dokuments: der Absatz baute und zeichnete noch,
            beim Schreiben des PDFs warf reportlab aber
            ``ValueError: format not resolved, probably missing URL scheme or
            undefined destination target for ''`` — derselbe Ausfall, den der Zweig
            beseitigt, nur an einer anderen Stelle. Dass "#" überdies der bisherige
            Default des Link-Marks war, zeigt: ein Link-Mark ohne Verweis hat den
            Bericht schon vor dem Zweig zerstört. Der Test fängt die Fehlerklasse ab,
            die erst beim Schreiben des Dokuments sichtbar wird.

        Erwartung:
            Für die verworfenen Verweise und für den erlaubten ein PDF mit %PDF-Kopf;
            für das Blindziel "#" ein ValueError.
        """
        for verweis in ("javascript:alert(1)", "data:text/html,<b>", "//127.0.0.1:9/x", None):
            with self.subTest(verweis=verweis):
                self.assertTrue(baue_absatz(self._ergebnis("Text", verweis)).startswith(b"%PDF"))
        self.assertTrue(baue_absatz(self._ergebnis("Text", "https://example.org/x"))
                        .startswith(b"%PDF"))
        with self.assertRaises(ValueError):
            baue_absatz('<a href="#">Text</a>')

    def test_text_im_link_bleibt_geflochten(self):
        """
        Was wird geprüft:
            Ein Absatz mit Markup im Text und zugleich in der Verweisadresse.

        Warum:
            Der Textteil war schon vor dem Zweig geflochten, die Adresse nicht. Beides
            zusammen muss passen, sonst ist eine der beiden Stellen über die andere zu
            hebeln.

        Erwartung:
            Der Text erscheint geflochten, die Adresse geflochten und erlaubt, und
            reportlab nimmt den gebauten Absatz an.
        """
        ergebnis = self._ergebnis('Einwand <b>wichtig', 'https://example.org/"x"')
        self.assertIn("Einwand &lt;b&gt;wichtig", ergebnis)
        self.assertNotIn('href="https://example.org/"x"', ergebnis)
        self.assertIn("&quot;x&quot;", ergebnis)
        Paragraph(ergebnis, STIL)


class PdfBerichtPraxisTests(TestCase):
    """Die PDF-Route mit vergifteten Feldern: der Bericht muss trotzdem entstehen."""

    def setUp(self):
        polygon = GEOSGeometry("POLYGON((0 0, 0 1, 1 1, 1 0, 0 0))")
        heute = timezone.now().date()
        gemeinde = AdministrativeOrganization.objects.create(name="Gemeinde Schilda")
        self.admin = User.objects.create_user(username="pdf_flucht", password="pw12345!")
        AdminOrgaUser.objects.create(organization=gemeinde, user=self.admin, is_admin=True)
        self.plan, self.beteiligung = {}, {}
        for plantyp, plan_model, beteiligung_model in (
                ("bplan", BPlan, BPlanBeteiligung),
                ("fplan", FPlan, FPlanBeteiligung)):
            plan = plan_model.objects.create(name="Plan unauffällig", geltungsbereich=polygon)
            plan.gemeinde.add(gemeinde)
            self.plan[plantyp] = plan
            self.beteiligung[plantyp] = beteiligung_model.objects.create(
                **{plantyp: plan, "bekanntmachung_datum": heute,
                   "start_datum": heute + timedelta(days=1),
                   "end_datum": heute + timedelta(days=30)})
        self.beitrag_model = {"bplan": BPlanBeteiligungBeitrag,
                              "fplan": FPlanBeteiligungBeitrag}
        self.stellungnahme_model = {"bplan": BPlanBeitragStellungnahme,
                                    "fplan": FPlanBeitragStellungnahme}
        self.client.login(username="pdf_flucht", password="pw12345!")

    def _beitrag(self, plantyp, **felder):
        felder.setdefault("titel", "Unauffälliger Titel")
        felder.setdefault("beschreibung", BESCHREIBUNG)
        felder.setdefault("eingangsdatum", timezone.now().date())
        felder.setdefault("typ", 1000)
        schlussel = "bplan_beteiligung" if plantyp == "bplan" else "fplan_beteiligung"
        return self.beitrag_model[plantyp].objects.create(
            **{schlussel: self.beteiligung[plantyp]}, **felder)

    def _pdf_abrufen(self, plantyp):
        antwort = self.client.get(reverse("beteiligungbeitrag-list-pdf", kwargs={
            "plantyp": plantyp, "planid": self.plan[plantyp].id,
            "beteiligungid": self.beteiligung[plantyp].id}))
        self.assertEqual(antwort.status_code, 200)
        self.assertEqual(antwort["Content-Type"], "application/pdf")
        bytes_ = b"".join(antwort.streaming_content)
        self.assertTrue(bytes_.startswith(b"%PDF"), "kein PDF")
        return bytes_

    def test_vergiftete_beitragsfelder_brechen_den_bericht_nicht(self):
        """
        Was wird geprüft:
            Ein Beitrag pro Planart mit Markup in Titel und E-Mail-Adresse, einem
            feindlichen Link in der Beschreibung und einer Verwaltungsstellungnahme,
            damit auch die Abwägungstabelle gebaut wird.

        Warum:
            Der Kern des Befunds: ein einzelner anonym möglicher Beitrag mit
            unbalanciertem <b> im Titel ließ den Paragraphen-Bau mit ValueError enden,
            die Route antwortete 500 — die Gemeinde konnte den Bericht des gesamten
            Verfahrens nicht mehr erstellen. Die E-Mail-Adresse prüft das Formular als
            E-Mail-Adresse, das Modell beim Speichern aber nicht (gemessen: ein
            Titel ``a<b>@example.com`` wurde unverändert gespeichert); ein Eintrag aus
            Verwaltungspflege oder Import kann also Markup führen.

        Erwartung:
            Für beide Planarten ein gültiges PDF (HTTP 200, Header %PDF).
        """
        beschreibung_mit_link = {
            "type": "doc",
            "content": [{"type": "paragraph", "content": [
                {"type": "text", "text": "Verweis ",
                 "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}]},
                {"type": "text", "text": " auf <b>Quelle</b>"}]}],
        }
        for plantyp in ("bplan", "fplan"):
            with self.subTest(plantyp=plantyp):
                beitrag = self._beitrag(plantyp, titel='Einwand <b>wichtig',
                                        email='a<b>@example.com',
                                        beschreibung=beschreibung_mit_link)
                self.stellungnahme_model[plantyp].objects.create(
                    beitrag=beitrag, bezug_beitrag=BESCHREIBUNG,
                    stellungnahme=BESCHREIBUNG, beruecksichtigung=["B"])
                self._pdf_abrufen(plantyp)

    def test_markup_in_anlagenname_und_planname_bricht_den_bericht_nicht(self):
        """
        Was wird geprüft:
            Anlagenname mit offenem <b>-Bereich und mit link-Tag, Dateiname mit Markup,
            Planame mit offenem <b>-Bereich.

        Warum:
            Anlagenname und Planame laufen unbehandelt in Paragraphen (Anlagenzeile,
            Deckblatt-Absatz). Gemessen endete der Bericht mit ValueError, sobald der
            Anlagenname ``Lichtbild <b>1`` oder der Planame ``BPlan <b>drin`` lautete.
            Beim Dateiname genügt die Messung nicht als Entwarnung: Djangos
            Speicherpfad vertilgt die Markup-Zeichen (``foto<b>"1.jpg`` landet als
            ``fotob1.jpg``), geflochten wird er trotzdem — ein & im Namen wäre sonst
            eine halbe Entity.

        Erwartung:
            Jeweils ein gültiges PDF.
        """
        beitrag = self._beitrag("bplan")
        BPlanBeteiligungBeitragAnhang.objects.create(
            beitrag=beitrag, name='Lichtbild <b>1', typ=BPlanBeteiligungBeitragAnhang.FOTO,
            attachment=SimpleUploadedFile('foto&<b>"1.jpg', b"bild", content_type="image/jpeg"))
        BPlan.objects.filter(pk=self.plan["bplan"].pk).update(name='BPlan <b>drin')
        self._pdf_abrufen("bplan")

        BPlanBeteiligungBeitragAnhang.objects.create(
            beitrag=beitrag, name='Karte <link href="http://127.0.0.1:9/x">',
            typ=BPlanBeteiligungBeitragAnhang.KARTE,
            attachment=SimpleUploadedFile("karte.png", b"bild", content_type="image/png"))
        self._pdf_abrufen("bplan")

    def test_unauffaelliger_bericht_wird_weiter_erstellt(self):
        """
        Was wird geprüft:
            Ein Bericht mit unauffälligen Werten, wie ihn die bestehende Suite fährt.

        Warum:
            Die Flucht darf existierenden Berichten nichts antun. Zusammen mit der
            Umkehrfreiheitsprüfung am Helfer (getPlainText) ist das die Zusage:
            vorhandene Berichte sehen aus wie vorher, nur die Markup-Wirkung fehlt.

        Erwartung:
            Gültiges PDF mit einer für den Bericht üblichen Größe.
        """
        beitrag = self._beitrag("bplan", titel="Ampel & Zierde", email="a@example.com")
        BPlanBeteiligungBeitragAnhang.objects.create(
            beitrag=beitrag, name="Lichtbild zur Einfahrt",
            typ=BPlanBeteiligungBeitragAnhang.FOTO,
            attachment=SimpleUploadedFile("foto.jpg", b"bild", content_type="image/jpeg"))
        self.assertGreater(len(self._pdf_abrufen("bplan")), 5000)
