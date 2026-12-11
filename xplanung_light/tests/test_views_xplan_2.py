"""
Tests für die Plan-Views in views/xplan.py (BPlan und FPlan nutzen dieselben Basisklassen):
Formulare, Listen, Detailseite, XML-Kontext und ZIP-Export.
"""

import tempfile
import shutil
import zipfile
import io
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.gis.geos import GEOSGeometry
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.forms.models import model_to_dict
from xplanung_light.models import (AdminOrgaUser, AdministrativeOrganization as Orga, BPlan, FPlan,
                                   BPlanSpezExterneReferenz, FPlanSpezExterneReferenz)
from xplanung_light.views.fplan import FPlanDetailXPlanLightView, FPlanDetailXPlanLightZipView
from xplanung_light.views.xplan import XPlanDetailXPlanLightView, XPlanDetailXPlanLightZipView

User = get_user_model()
SQUARE, TALL, TRIANGLE = ("((0 0, 0 1, 1 1, 1 0, 0 0))",
                          "((0 0, 0 2, 1 2, 1 0, 0 0))", "((0 0, 0 1, 1 0, 0 0))")
_MEDIA = tempfile.mkdtemp()


def geom(model, field, ring):
    """Erzeugt aus einem Ringtext (WKT) Polygon oder MultiPolygon passend zum Geometriefeld."""
    multi = model._meta.get_field(field).geom_type == "MULTIPOLYGON"
    return GEOSGeometry(f"MULTIPOLYGON({ring})" if multi else f"POLYGON{ring}", srid=4326)


def post_data(plan, form_fields, gemeinde):
    """
    Baut POST-Daten aus einem bestehenden Plan, beschränkt auf die Felder des Formulars. Leere
    Werte werden weggelassen, Geometrien als EWKT übergeben, Häkchenfelder als on; die Gemeinden
    werden aus der Liste gesetzt.
    """
    data = {}
    for name, value in model_to_dict(plan).items():
        if name not in form_fields or name == "gemeinde" or value in (None, ""):
            continue
        if hasattr(value, "ewkt"):
            value = value.ewkt
        elif isinstance(value, bool):
            if not value:
                continue
            value = "on"
        data[name] = value
    data["gemeinde"] = [o.pk for o in gemeinde]
    return data


@override_settings(MEDIA_ROOT=_MEDIA)
class XPlanViewTests(TestCase):
    """
    Verhalten der Plan-Views für beide Plantypen.

    setUp: Organisation OG A (Geometrie höher als breit) mit Administrator admin_a, Organisation
    OG B ohne Geometrie, ein Superuser, und je ein öffentlicher Plan mit dreieckigem
    Geltungsbereich (weniger als fünf Stützpunkte) in OG A. Dateien landen in einem temporären
    MEDIA_ROOT.
    """

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_MEDIA, ignore_errors=True)

    def setUp(self):
        self.orga = Orga.objects.create(
            name="OG A", ls="07", ks="316", gs="001", geometry=geom(Orga, "geometry", TALL))
        self.flat = Orga.objects.create(
            name="OG B", ls="07", ks="316", gs="002")          # ohne Geometrie
        self.admin = User.objects.create_user("admin_a", password="pw")
        AdminOrgaUser.objects.create(
            organization=self.orga, user=self.admin, is_admin=True)
        User.objects.create_superuser("root", "root@example.com", "pw")
        self.plans = {}
        for plantyp, model in (("bplan", BPlan), ("fplan", FPlan)):
            plan = model.objects.create(name=f"{plantyp} Dreieck", public=True, nummer=1,
                                        geltungsbereich=geom(model, "geltungsbereich", TRIANGLE))   # < 5 Stützpunkte
            plan.gemeinde.add(self.orga)
            self.plans[plantyp] = plan

    def test_create_form_get_for_superuser_and_admin(self):
        """
        Was wird geprüft:
            GET auf das Anlegen-Formular für Superuser und Organisations-Administrator
            (BPlan und FPlan).

        Warum:
            Beide Rollen müssen Pläne anlegen können; die Karte benötigt zusätzliche
            Hintergrund- und Overlay-Layer.

        Erwartung:
            Status 200; further_base_layers und overlay_layers stehen im Kontext.
        """
        cfg = {**settings.XPLANUNG_LIGHT_CONFIG,
               "further_base_layers": [], "overlay_layers": []}
        for plantyp in self.plans:
            for who in ("root", "admin_a"):
                with self.subTest(plantyp=plantyp, who=who), override_settings(XPLANUNG_LIGHT_CONFIG=cfg):
                    self.client.login(username=who, password="pw")
                    r = self.client.get(reverse(f"{plantyp}-create"))
                    self.assertEqual(r.status_code, 200)
                    self.assertIn("further_base_layers", r.context)
                    self.assertIn("overlay_layers", r.context)

    def test_update_form_get_has_layers_and_history(self):
        """
        Was wird geprüft:
            GET auf das Bearbeiten-Formular.

        Warum:
            Regressionstest: Die Update-View hatte get_context_data doppelt; die zweite
            Fassung überschrieb die erste, und die Layer fehlten im Kontext.

        Erwartung:
            Status 200; further_base_layers und letzte_aenderung_am stehen im Kontext.
        """
        cfg = {**settings.XPLANUNG_LIGHT_CONFIG,
               "further_base_layers": [], "overlay_layers": []}
        self.client.login(username="admin_a", password="pw")
        for plantyp, plan in self.plans.items():
            with self.subTest(plantyp=plantyp), override_settings(XPLANUNG_LIGHT_CONFIG=cfg):
                r = self.client.get(
                    reverse(f"{plantyp}-update", kwargs={"pk": plan.pk}))
                self.assertEqual(r.status_code, 200)
                self.assertIn("further_base_layers", r.context)
                self.assertIn("letzte_aenderung_am", r.context)

    def test_lists_for_non_superuser_and_public(self):
        """
        Was wird geprüft:
            Planliste eines Organisations-Administrators und öffentliche Liste ohne
            Anmeldung.

        Warum:
            Nutzer sollen nur ihre eigenen Pläne verwalten, Besucher alle öffentlichen
            sehen.

        Erwartung:
            Der Administrator sieht genau seinen Plan; die öffentliche Liste hat einen
            Marker.
        """
        for plantyp, plan in self.plans.items():
            with self.subTest(plantyp=plantyp):
                self.client.login(username="admin_a", password="pw")
                r = self.client.get(reverse(f"{plantyp}-list"))
                self.assertEqual(r.status_code, 200)
                self.assertEqual(
                    [p.name for p in r.context["object_list"]], [plan.name])
                self.client.logout()
                r = self.client.get(reverse(f"{plantyp}-public-list"))
                self.assertEqual(r.status_code, 200)
                self.assertEqual(len(r.context["markers"]["features"]), 1)

    def test_html_list_hides_non_public_plans_for_anonymous(self):
        """
        Was wird geprüft:
            Die HTML-Liste für GetFeatureInfo (bplan-list-html) ohne Anmeldung, mit
            einem zusätzlichen nicht-öffentlichen Plan; einmal unfiltered, einmal
            gezielt nach der pk des nicht-öffentlichen Plans gefiltert (pk__in).

        Warum:
            Die Route ist ohne Login erreichbar. Bewusst nicht publizierte Pläne
            (z. B. in Aufstellung befindliche) dürfen dort nicht auftauchen — auch
            nicht, wenn ihre pk direkt über den Filter angefragt wird. Der Fix in
            XPlanListViewHtml greift in der Basisklasse und gilt damit auch für die
            (derzeit auskommentierte) FPlan-Route.

        Erwartung:
            Status 200; der nicht-öffentliche Plan fehlt in beiden Antworten, der
            öffentliche ist enthalten.
        """
        hidden = BPlan.objects.create(
            name="bplan vertraulich", public=False, nummer=2,
            geltungsbereich=geom(BPlan, "geltungsbereich", TRIANGLE))
        hidden.gemeinde.add(self.orga)
        url = reverse("bplan-list-html")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        names = [p.name for p in r.context["object_list"]]
        self.assertIn("bplan Dreieck", names)
        self.assertNotIn(hidden.name, names)
        r = self.client.get(url, {"pk__in": hidden.pk})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(hidden.name, [p.name for p in r.context["object_list"]])

    # ein 500 wäre die Mixin-Reihenfolge
    def test_anonymous_cannot_use_management_views(self):
        """
        Was wird geprüft:
            Anonymer Zugriff auf Liste, Anlegen, Bearbeiten und Löschen.

        Warum:
            Die Reihenfolge der Mixins entscheidet, ob ein Serverfehler (500) statt der
            Anmeldeaufforderung entsteht.

        Erwartung:
            Weiterleitung oder 401/403, nie ein Serverfehler.
        """
        for plantyp, plan in self.plans.items():
            for name, kw in ((f"{plantyp}-list", {}), (f"{plantyp}-create", {}),
                             (f"{plantyp}-update", {"pk": plan.pk}), (f"{plantyp}-delete", {"pk": plan.pk})):
                with self.subTest(view=name):
                    self.assertIn(self.client.get(
                        reverse(name, kwargs=kw)).status_code, (302, 401, 403))

    def test_detail_gemeinden_extent(self):
        """
        Was wird geprüft:
            Detailseite: Ausdehnung der zugeordneten Gemeinden für die Karte.

        Warum:
            Gemeinden ohne Geometrie dürfen die Seite nicht zerstören.

        Erwartung:
            Mit OG A (hat Geometrie) gibt es eine Ausdehnung, mit OG B (ohne Geometrie)
            None.
        """
        for plantyp, plan in self.plans.items():
            with self.subTest(plantyp=plantyp):
                url = reverse(f"{plantyp}-detail", kwargs={"pk": plan.pk})
                # OG A: höher als breit
                self.assertIsNotNone(self.client.get(
                    url).context["gemeinden_extent"])
                plan.gemeinde.set([self.flat])
                # Gemeinde ohne Geometrie
                self.assertIsNone(self.client.get(
                    url).context["gemeinden_extent"])

    # --- XML-Kontext und ZIP -------------------------------------------------------
    def make_attachment(self, plantyp, typ, public=True, name="a.pdf"):
        """Legt einen Anhang des angegebenen Typs und Sichtbarkeit am Plan des Plantyps an."""
        model, fk = (BPlanSpezExterneReferenz, "bplan") if plantyp == "bplan" else (
            FPlanSpezExterneReferenz, "fplan")
        # TODO: weitere Pflichtfelder wie in PlanAttachmentTests.make ergänzen
        return model.objects.create(**{fk: self.plans[plantyp]}, typ=typ, public=public,
                                    attachment=SimpleUploadedFile(name, b"daten"))

    @staticmethod
    def anonymous_request():
        """Liefert einen GET-Request mit anonymem Benutzer."""
        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        return request

    def test_ref_scan_is_found_regardless_of_attachment_order(self):
        """
        Was wird geprüft:
            Kontext der XML-Detailansicht mit Rasterscan (Typ 99999) und einem weiteren
            Anhang, der danach kommt.

        Warum:
            Regressionstest: Die Schleife setzte ref_scan bei jedem späteren Anhang anderen
            Typs wieder auf None.

        Erwartung:
            ref_scan ist der Scan und bereich_0_uuid ist gesetzt.
        """
        for plantyp, view_cls in (("bplan", XPlanDetailXPlanLightView), ("fplan", FPlanDetailXPlanLightView)):
            with self.subTest(plantyp=plantyp):
                scan = self.make_attachment(plantyp, "99999", name="scan.tif")
                # kommt nach dem Scan
                self.make_attachment(plantyp, "1000", name="spaeter.pdf")
                view = view_cls()
                view.setup(self.anonymous_request(), pk=self.plans[plantyp].pk)
                view.object = view.get_object()
                context = view.get_context_data()
                self.assertEqual(context["ref_scan"], scan)
                self.assertIn("bereich_0_uuid", context)

    def test_zip_contains_public_attachments_only(self):
        """
        Was wird geprüft:
            ZIP-Export mit einem öffentlichen und einem internen Anhang (anonym abgerufen).

        Warum:
            Interne Anhänge dürfen nie in ein öffentlich abrufbares Archiv gelangen.

        Erwartung:
            Status 200; das ZIP enthält xplan.gml und nur den öffentlichen Anhang.
        """
        for plantyp, view_cls in (("bplan", XPlanDetailXPlanLightZipView), ("fplan", FPlanDetailXPlanLightZipView)):
            with self.subTest(plantyp=plantyp):
                self.make_attachment(plantyp, "1000", name="oeffentlich.pdf")
                self.make_attachment(
                    plantyp, "1000", public=False, name="intern.pdf")
                response = view_cls.as_view()(self.anonymous_request(),
                                              pk=self.plans[plantyp].pk)
                self.assertEqual(response.status_code, 200)
                with zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content))) as zf:
                    names = zf.namelist()
                # xplan.gml + öffentlicher Anhang
                self.assertEqual(len(names), 2)
                self.assertIn("xplan.gml", names)

    def test_update_with_foreign_gemeinde_on_plan(self):
        """
        Was wird geprüft:
            Ein Administrator von OG A speichert einen Plan, der zusätzlich der fremden
            Gemeinde OG B gehört, und ändert nur den Namen.

        Warum:
            Regressionstest: Fremde Gemeinden wurden als Änderung gewertet, sodass solche
            Pläne nie gespeichert werden konnten.

        Erwartung:
            Weiterleitung nach dem Speichern, neuer Name, beide Gemeinden bleiben
            zugeordnet.
        """
        plan = self.plans["bplan"]
        # admin_a ist dort kein Admin
        plan.gemeinde.add(self.flat)
        self.client.login(username="admin_a", password="pw")
        url = reverse("bplan-update", kwargs={"pk": plan.pk})
        form = self.client.get(url).context["form"]
        data = post_data(plan, form.fields, [self.orga, self.flat])
        data["name"] = "Neuer Name"
        r = self.client.post(url, data)
        self.assertEqual(r.status_code, 302,
                         r.context["form"].errors if r.context else "")
        plan.refresh_from_db()
        self.assertEqual(plan.name, "Neuer Name")
        self.assertEqual(set(plan.gemeinde.all()), {self.orga, self.flat})

    def test_create_post_as_orga_admin(self):
        """
        Was wird geprüft:
            Anlegen eines Plans per POST als Organisations-Administrator, einmal mit eigener
            und einmal mit fremder Gemeinde.

        Warum:
            Nutzer dürfen nur für Gemeinden planen, die sie verwalten.

        Erwartung:
            Eigene Gemeinde: Weiterleitung und Plan existiert. Fremde Gemeinde: Formular
            wird erneut angezeigt (200), nichts wird angelegt.
        """
        self.client.login(username="admin_a", password="pw")
        for plantyp, plan in self.plans.items():
            with self.subTest(plantyp=plantyp):
                model, url = type(plan), reverse(f"{plantyp}-create")
                form = self.client.get(url).context["form"]
                data = post_data(plan, form.fields, [self.orga])
                data["name"] = f"{plantyp} neu"
                data["nummer"] = f"{plantyp}-neu"
                r = self.client.post(url, data)
                self.assertEqual(r.status_code, 302,
                                 r.context["form"].errors if r.context else "")
                self.assertTrue(model.objects.filter(
                    name=f"{plantyp} neu").exists())
                # fremde Gemeinde nicht wählbar
                data.update(name=f"{plantyp} fremd", gemeinde=[self.flat.pk])
                self.assertEqual(self.client.post(url, data).status_code, 200)
                self.assertFalse(model.objects.filter(
                    name=f"{plantyp} fremd").exists())
