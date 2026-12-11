"""
Tests zu Layer-Kennung und Eindeutigkeit der Plannummer (helper/plan_kennung.py).

Der Layername eines Plans ist ``BPlan.<ags>.<nummer>``. Die Nummer bleibt der
Normalfall (Konvention nummer.nummeraenderung); taugt sie nicht als Layername,
wird eine kurze, gespeicherte Kennung verwendet. Je Gemeinde muss die Nummer
eindeutig sein.
"""

from django.apps import apps
from django.contrib.gis.geos import Polygon
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms import ValidationError
from django.test import TestCase

import mapscript

from xplanung_light.forms import (
    BPlanCreateForm, BPlanUpdateForm, FPlanCreateForm, FPlanUpdateForm, NummerEindeutigMixin)
from xplanung_light.helper.mapfile import MapfileGenerator
from xplanung_light.helper.plan_kennung import (
    erzeuge_kennung, konflikt_meldung, nummer_ist_kennung, nummer_konflikte)
from xplanung_light.helper.xplanung import XPlanung
from xplanung_light.models import AdministrativeOrganization, BPlan, FPlan

FLAECHE = Polygon.from_bbox((7.0, 50.0, 7.1, 50.1))


def neuer_plan(klasse, name, nummer, *gemeinden):
    plan = klasse.objects.create(name=name, nummer=nummer, planart="10000", public=True, geltungsbereich=FLAECHE)
    plan.gemeinde.set(gemeinden)
    return plan


class NummerIstKennungTests(TestCase):
    """Welche Nummern als Layername taugen."""

    def test_uebliche_nummern_taugen(self):
        for nummer in ["12", "12.1", "BP-2026-001", "12/2020", "Am Markt 3", "Nr. 7_a", "Müllerstraße 4", "156.2"]:
            with self.subTest(nummer=nummer):
                self.assertTrue(nummer_ist_kennung(nummer))

    def test_zeichen_die_layernamen_stoeren_taugen_nicht(self):
        for nummer in ["Plan'1", 'Plan"1', "Plan\\", "12,1", "a&b", "a<b", "a>b", "a#b", "100%", "was?",
                       "a\nb", "a\tb", "a\x00b", " 12", "12 ", "", None]:
            with self.subTest(nummer=nummer):
                self.assertFalse(nummer_ist_kennung(nummer))

    def test_zu_lange_nummer_taugt_nicht(self):
        self.assertTrue(nummer_ist_kennung("a" * 56))
        self.assertFalse(nummer_ist_kennung("a" * 57))


class ErzeugeKennungTests(TestCase):
    """Der Generator liefert kurze, stabile Kennungen."""

    def test_format_ist_kurz_und_urlsicher(self):
        kennung = erzeuge_kennung("Plan'1", lambda k: False)
        self.assertRegex(kennung, r"^k[a-z2-7]{7}$")
        self.assertTrue(nummer_ist_kennung(kennung))

    def test_gleicher_text_gleiche_kennung(self):
        self.assertEqual(erzeuge_kennung("Plan'1", lambda k: False), erzeuge_kennung("Plan'1", lambda k: False))

    def test_normalisierung_ignoriert_gross_klein_und_rand(self):
        self.assertEqual(erzeuge_kennung("Plan'1", lambda k: False), erzeuge_kennung("  PLAN'1 ", lambda k: False))

    def test_unterschiedliche_texte_unterschiedliche_kennungen(self):
        texte = [f"Plan'{i}" for i in range(500)]
        kennungen = {erzeuge_kennung(t, lambda k: False) for t in texte}
        self.assertEqual(len(kennungen), len(texte))

    def test_bei_kollision_wird_weitergesucht(self):
        erste = erzeuge_kennung("Plan'1", lambda k: False)
        zweite = erzeuge_kennung("Plan'1", lambda k: k == erste)
        self.assertNotEqual(erste, zweite)
        self.assertRegex(zweite, r"^k[a-z2-7]{7}$")

    def test_sind_alle_abschnitte_belegt_hilft_ein_zaehler(self):
        belegt = set()

        def ist_belegt(k):
            if len(k) == 8:
                belegt.add(k)
                return True
            return False
        kennung = erzeuge_kennung("Plan'1", ist_belegt)
        self.assertEqual(len(kennung), 9)
        self.assertTrue(kennung.endswith("2"))


class PlanKennungModellTests(TestCase):
    """BPlan.save() vergibt die Kennung, layer_name_teil wählt den Layernamen."""

    def setUp(self):
        self.orga = AdministrativeOrganization.objects.create(name="Ortsgemeinde Schilda", ls="07", ks="111", gs="000")

    def test_taugliche_nummer_bekommt_keine_kennung(self):
        plan = neuer_plan(BPlan, "A", "12.1", self.orga)
        self.assertIsNone(plan.layer_kennung)
        self.assertEqual(plan.layer_name_teil, "12.1")

    def test_untaugliche_nummer_bekommt_kennung(self):
        plan = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        self.assertRegex(plan.layer_kennung, r"^k[a-z2-7]{7}$")
        self.assertEqual(plan.layer_name_teil, plan.layer_kennung)

    def test_kennung_bleibt_beim_erneuten_speichern(self):
        plan = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        kennung = plan.layer_kennung
        plan.name = "B"
        plan.save()
        plan.refresh_from_db()
        self.assertEqual(plan.layer_kennung, kennung)

    def test_kennung_bleibt_bei_wechsel_auf_andere_untaugliche_nummer(self):
        plan = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        kennung = plan.layer_kennung
        plan.nummer = "Plan,2"
        plan.save()
        self.assertEqual(plan.layer_kennung, kennung)

    def test_wechsel_auf_taugliche_nummer_verwendet_die_nummer(self):
        plan = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        kennung = plan.layer_kennung
        plan.nummer = "12.1"
        plan.save()
        self.assertEqual(plan.layer_name_teil, "12.1")
        self.assertEqual(plan.layer_kennung, kennung)
        # und zurück auf eine untaugliche: dieselbe Kennung wie zuvor
        plan.nummer = "Plan'3"
        plan.save()
        self.assertEqual(plan.layer_name_teil, kennung)

    def test_zwei_untaugliche_nummern_zwei_kennungen(self):
        a = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        b = neuer_plan(BPlan, "B", "Plan'2", self.orga)
        self.assertNotEqual(a.layer_kennung, b.layer_kennung)

    def test_belegte_kennung_wird_uebersprungen(self):
        erste = erzeuge_kennung("Plan'1", lambda k: False)
        neuer_plan(BPlan, "Besetzt", erste, self.orga)   # Nummer entspricht dem ersten Kandidaten
        plan = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        self.assertNotEqual(plan.layer_kennung, erste)

    def test_leere_nummer_hat_keinen_layernamen_teil(self):
        plan = neuer_plan(BPlan, "A", "", self.orga)
        self.assertIsNone(plan.layer_name_teil)


class NummerKonflikteTests(TestCase):
    """Die Nummer muss je Gemeinde und Plantyp eindeutig sein."""

    def setUp(self):
        self.a = AdministrativeOrganization.objects.create(name="Schilda", ls="07", ks="111", gs="000")
        self.b = AdministrativeOrganization.objects.create(name="Bielstadt", ls="07", ks="111", gs="001")

    def test_gleiche_nummer_in_gleicher_gemeinde_ist_konflikt(self):
        plan = neuer_plan(BPlan, "A", "12.1", self.a)
        konflikte = nummer_konflikte(BPlan, "12.1", [self.a])
        self.assertEqual(konflikte, [(self.a, plan)])
        self.assertIn("12.1", konflikt_meldung("12.1", konflikte))

    def test_gleiche_nummer_in_anderer_gemeinde_ist_frei(self):
        neuer_plan(BPlan, "A", "12.1", self.a)
        self.assertEqual(nummer_konflikte(BPlan, "12.1", [self.b]), [])

    def test_plan_mit_mehreren_gemeinden(self):
        plan = neuer_plan(BPlan, "A", "12.1", self.a, self.b)
        konflikte = nummer_konflikte(BPlan, "12.1", [self.a, self.b])
        self.assertEqual(konflikte, [(self.a, plan), (self.b, plan)])

    def test_eigener_plan_ist_kein_konflikt(self):
        plan = neuer_plan(BPlan, "A", "12.1", self.a)
        self.assertEqual(nummer_konflikte(BPlan, "12.1", [self.a], ausser_pk=plan.pk), [])

    def test_plantypen_sind_getrennt(self):
        neuer_plan(BPlan, "A", "12.1", self.a)
        self.assertEqual(nummer_konflikte(FPlan, "12.1", [self.a]), [])

    def test_fplan_hat_eigene_pruefung(self):
        plan = neuer_plan(FPlan, "F", "3", self.a)
        self.assertEqual(nummer_konflikte(FPlan, "3", [self.a]), [(self.a, plan)])

    def test_nummer_gleich_gespeicherter_kennung_ist_konflikt(self):
        plan = neuer_plan(BPlan, "A", "Plan'1", self.a)
        self.assertEqual(nummer_konflikte(BPlan, plan.layer_kennung, [self.a]), [(self.a, plan)])

    def test_leere_nummer_ist_nie_konflikt(self):
        neuer_plan(BPlan, "A", "", self.a)
        self.assertEqual(nummer_konflikte(BPlan, "", [self.a]), [])


class NummerFormularTests(TestCase):
    """Die vier Plan-Formulare prüfen die Eindeutigkeit."""

    def setUp(self):
        self.a = AdministrativeOrganization.objects.create(name="Schilda", ls="07", ks="111", gs="000")
        self.b = AdministrativeOrganization.objects.create(name="Bielstadt", ls="07", ks="111", gs="001")

    def daten(self, nummer, gemeinde, name="Neuer Plan"):
        return {"name": name, "nummer": nummer, "public": True, "planart": "10000", "massstab": 1000,
                "gemeinde": [gemeinde.pk], "geltungsbereich": "POLYGON((0 0, 0 1, 1 1, 1 0, 0 0))"}

    def test_alle_vier_formulare_nutzen_die_pruefung(self):
        for form in (BPlanCreateForm, BPlanUpdateForm, FPlanCreateForm, FPlanUpdateForm):
            self.assertTrue(issubclass(form, NummerEindeutigMixin), form)

    def test_neuer_plan_mit_vergebener_nummer_wird_abgelehnt(self):
        neuer_plan(BPlan, "Alt", "12.1", self.a)
        form = BPlanCreateForm(data=self.daten("12.1", self.a))
        self.assertFalse(form.is_valid())
        self.assertIn("nummer", form.errors)
        self.assertIn("bereits vergeben", form.errors["nummer"][0])

    def test_gleiche_nummer_in_anderer_gemeinde_ist_erlaubt(self):
        neuer_plan(BPlan, "Alt", "12.1", self.a)
        form = BPlanCreateForm(data=self.daten("12.1", self.b))
        self.assertTrue(form.is_valid(), form.errors.as_json())

    def test_fplan_formular_prueft_ebenfalls(self):
        neuer_plan(FPlan, "Alt", "3", self.a)
        form = FPlanCreateForm(data=self.daten("3", self.a))
        self.assertFalse(form.is_valid())
        self.assertIn("nummer", form.errors)

    def test_aendern_mit_eigener_nummer_ist_erlaubt(self):
        plan = neuer_plan(BPlan, "Alt", "12.1", self.a)
        form = BPlanUpdateForm(data=self.daten("12.1", self.a, name="Alt geaendert"), instance=plan)
        self.assertTrue(form.is_valid(), form.errors.as_json())

    def test_aendern_auf_vergebene_nummer_wird_abgelehnt(self):
        neuer_plan(BPlan, "Eins", "12.1", self.a)
        zwei = neuer_plan(BPlan, "Zwei", "12.2", self.a)
        form = BPlanUpdateForm(data=self.daten("12.1", self.a, name="Zwei"), instance=zwei)
        self.assertFalse(form.is_valid())
        self.assertIn("nummer", form.errors)

    def test_hinweis_zur_konvention_steht_am_feld(self):
        form = BPlanCreateForm()
        self.assertIn("Nummer.Änderung", form.fields["nummer"].help_text)

    def test_untaugliche_nummer_wird_angenommen_und_bekommt_kennung(self):
        form = BPlanCreateForm(data=self.daten("Plan'1", self.a))
        self.assertTrue(form.is_valid(), form.errors.as_json())
        plan = form.save()
        self.assertTrue(plan.layer_kennung)


class MapfileKennungTests(TestCase):
    """Das Mapfile verwendet Nummer oder Kennung und bleibt ladbar."""

    def setUp(self):
        self.orga = AdministrativeOrganization.objects.create(name="Schilda", ls="07", ks="111", gs="000")

    def layernamen(self):
        mapfile = MapfileGenerator().generate_mapfile(
            self.orga.pk, "http://testserver/ows/", "http://testserver/bplan/1000000/iso")
        config = apps.get_app_config("xplanung_light").mapserver_config
        if config:
            mapobj = mapscript.msLoadMapFromString(mapfile, "/tmp/", config)
        else:
            # ältere mapscript-Versionen kennen den dritten Parameter nicht
            mapobj = mapscript.msLoadMapFromString(mapfile, "/tmp/")
        return [mapobj.getLayer(i).name for i in range(mapobj.numlayers)]

    def test_taugliche_nummer_bleibt_layername(self):
        neuer_plan(BPlan, "A", "12.1", self.orga)
        self.assertIn("BPlan.07111000.12.1", self.layernamen())

    def test_untaugliche_nummer_macht_das_mapfile_nicht_kaputt(self):
        for nummer in ["Plan'1", "Plan\\", 'Plan"1', "12,1"]:
            with self.subTest(nummer=nummer):
                BPlan.objects.all().delete()
                plan = neuer_plan(BPlan, "A", nummer, self.orga)
                namen = self.layernamen()
                self.assertIn("BPlan.07111000." + plan.layer_kennung, namen)

    def test_layername_der_kennung_bleibt_nach_nummernwechsel(self):
        plan = neuer_plan(BPlan, "A", "Plan'1", self.orga)
        vorher = "BPlan.07111000." + plan.layer_kennung
        plan.nummer = "Plan'2"
        plan.save()
        self.assertIn(vorher, self.layernamen())


def gml(nummer, name="Importplan"):
    return SimpleUploadedFile("plan.gml", (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xplan:XPlanAuszug xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:xplan="http://www.xplanung.de/xplangml/6/0">'
        '<gml:featureMember><xplan:BP_Plan gml:id="GML_testplan">'
        f'<xplan:name>{name}</xplan:name><xplan:nummer>{nummer}</xplan:nummer>'
        '<xplan:raeumlicherGeltungsbereich><gml:Polygon srsName="EPSG:25832" gml:id="GML_g"><gml:exterior><gml:LinearRing>'
        '<gml:posList>430000 5470000 430200 5470000 430200 5470200 430000 5470200 430000 5470000</gml:posList>'
        '</gml:LinearRing></gml:exterior></gml:Polygon></xplan:raeumlicherGeltungsbereich>'
        '<xplan:gemeinde><xplan:XP_Gemeinde><xplan:ags>07111000</xplan:ags>'
        '<xplan:gemeindeName>Schilda</xplan:gemeindeName></xplan:XP_Gemeinde></xplan:gemeinde>'
        '<xplan:planArt>10000</xplan:planArt></xplan:BP_Plan></gml:featureMember></xplan:XPlanAuszug>'
    ).encode("utf-8"), content_type="text/xml")


class GmlImportNummerTests(TestCase):
    """Der GML-Import lehnt vergebene Nummern ab."""

    def setUp(self):
        self.orga = AdministrativeOrganization.objects.create(name="Schilda", ls="07", ks="111", gs="000")

    def test_neuer_plan_mit_freier_nummer_wird_angelegt(self):
        self.assertTrue(XPlanung(gml("12.1")).import_plan())
        self.assertEqual(BPlan.objects.get().nummer, "12.1")

    def test_neuer_plan_mit_vergebener_nummer_wird_abgelehnt(self):
        neuer_plan(BPlan, "Anderer Plan", "12.1", self.orga)
        with self.assertRaises(ValidationError) as fehler:
            XPlanung(gml("12.1")).import_plan()
        self.assertIn("bereits vergeben", str(fehler.exception))
        self.assertEqual(BPlan.objects.count(), 1)

    def test_ueberschreiben_mit_vergebener_nummer_wird_abgelehnt(self):
        neuer_plan(BPlan, "Anderer Plan", "12.1", self.orga)
        eigener = neuer_plan(BPlan, "Importplan", "99", self.orga)
        with self.assertRaises(ValidationError):
            XPlanung(gml("12.1")).import_plan(overwrite=True)
        eigener.refresh_from_db()
        self.assertEqual(eigener.nummer, "99")

    def test_ueberschreiben_mit_eigener_nummer_geht(self):
        neuer_plan(BPlan, "Importplan", "12.1", self.orga)
        self.assertTrue(XPlanung(gml("12.1")).import_plan(overwrite=True))

    def test_untaugliche_nummer_aus_gml_bekommt_kennung(self):
        self.assertTrue(XPlanung(gml("Plan&apos;1")).import_plan())
        self.assertTrue(BPlan.objects.get().layer_kennung)


class NummerAlsZahlTests(TestCase):
    """Eine Nummer, die als Zahl übergeben wird, darf nichts zerstören."""

    def test_zahl_als_nummer(self):
        orga = AdministrativeOrganization.objects.create(name="Schilda", ls="07", ks="111", gs="000")
        plan = neuer_plan(BPlan, "A", 123, orga)
        self.assertIsNone(plan.layer_kennung)
        self.assertEqual(plan.layer_name_teil, "123")
