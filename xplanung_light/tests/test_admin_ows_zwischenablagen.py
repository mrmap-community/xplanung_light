# -*- coding: utf-8 -*-
"""Admin-Oberfläche für die OWS-Zwischenablagen.

Was wird geprüft: Dass die Seite nur für Personal erreichbar ist, dass sie
Dateizahl und Volumen der drei Zwischenablagen unter MEDIA_ROOT richtig
ausweist, dass das Leeren per POST wirkt — und vor allem, dass es Grenzen
einhält: nur die bekannten Zwischenablagen, keine Symlinks, keine frischen
Temp-Dateien, und ohne Bestätigungshäkchen gar nichts.

Warum: Die Oberfläche löscht Dateien im MEDIA_ROOT von Produktion. Ein
Verzeichnis, das sie nicht löschen dürfte, oder ein beim Schreiben geöffnetes
Temp-Gelege, das sie wegnehmen würde, sind keine Schönheitsfehler. Dazu kommt
der Nachweis der Volumen-Anzeige: ohne sie ist das Modul nur ein Knopf.

Erwartung: anonym 302 auf die Login-Seite, ohne is_staff 403; die Tabelle
nennt die angelegten Dateien mit ihrer Bytezahl; „Alles leeren" braucht das
Häkchen; ein Symlink nach außen überlebt mitsamt seinem Ziel; ein
*.gpkg.tmp<pid> jenseits der Frist verschwindet, ein frisches bleibt.
"""
import datetime
import os
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings

from xplanung_light.views.ows_zwischenablagen import (
    ZWISCHENABLAGEN, TEMP_MINDESTALTER_SEKUNDEN, leeren, bestand,
    menschen_groesse)

SEITE = "/admin/xplanung_light/ows-zwischenablagen/"


class OwsZwischenablagenTests(TestCase):

    def setUp(self):
        self.grund = tempfile.mkdtemp(prefix="ows-loeschen-")
        self.anderer = tempfile.mkdtemp(prefix="ows-fremd-")
        self.override = override_settings(MEDIA_ROOT=self.grund)
        self.override.enable()
        for name in ZWISCHENABLAGEN:
            os.makedirs(os.path.join(self.grund, name), exist_ok=True)
        self.personal = User.objects.create_user(
            "ruesthaus", password="x", is_staff=True)
        self.client.force_login(self.personal)
        cache.clear()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.grund, ignore_errors=True)
        shutil.rmtree(self.anderer, ignore_errors=True)

    def _datei(self, verzeichnis, name, groesse=10, vor_alter_sekunden=0):
        pfad = os.path.join(self.grund, verzeichnis, name)
        with open(pfad, "wb") as datei:
            datei.write(b"x" * groesse)
        if vor_alter_sekunden:
            zeit = datetime.datetime.now().timestamp() - vor_alter_sekunden
            os.utime(pfad, (zeit, zeit))
        return pfad

    # --- Zugang -------------------------------------------------------------

    def test_anonym_kommt_nicht_an_die_dateien(self):
        """Ohne Anmeldung führt der Weg zur Login-Seite, nicht zur Liste der
        Cache-Inhalte — die verrät sonst Plannamen und Datenmengen."""
        self.client.logout()
        antwort = self.client.get(SEITE)
        self.assertEqual(antwort.status_code, 302)
        self.assertIn("/admin/login/", antwort["Location"])

    def test_nicht_personal_kommt_nicht_an_die_dateien(self):
        """Angemeldet, aber ohne is_staff: weder Ansicht noch Löschung.

        Warum: Die Oberfläche löscht Dateien in Produktion, das ist keine
        Bürgerfunktion. admin.site.admin_view prüft has_permission() und antwor-
        tet mit redirect_to_login — also 302 auf die Admin-Login-Seite, nicht
        403 (im Django-Quelltext gelesen, nicht vermutet). Entschlossen wird
        hier der gefährlichere Weg: der POST, weil er löscht."""
        self.client.logout()
        buerger = User.objects.create_user("buerger", password="x")
        self.client.force_login(buerger)
        self._datei("ows_gmlcache", "bplan_3_abc.gml", groesse=40)
        antwort = self.client.get(SEITE)
        self.assertEqual(antwort.status_code, 302)
        self.assertIn("/admin/login/", antwort["Location"])
        antwort = self.client.post(SEITE, {"verzeichnis": "ows_gmlcache",
                                          "aktion": "alles", "bestaetigt": "1"})
        self.assertEqual(antwort.status_code, 302)
        self.assertEqual(len(os.listdir(os.path.join(
            self.grund, "ows_gmlcache"))), 1, "Nicht-Personal hat gelöscht")

    # --- Anzeige ------------------------------------------------------------

    def test_tabelle_nennt_dateien_und_volumen(self):
        """Was: je Zwischenablage zwei bekannte Dateien. Warum: ohne die
        Volumen-Anzeige ist das Modul nur ein Löschknopf, und den kann man
        auch in der Shell drücken. Erwartung: Dateizahl und Bytezahl stehen
        im Kontext der Seite."""
        self._datei("ows_gmlcache", "bplan_3_abc.gml", groesse=1000)
        self._datei("ows_gmlcache", "bplan_4_def.gml", groesse=250)
        antwort = self.client.get(SEITE)
        self.assertEqual(antwort.status_code, 200)
        eintrag = {e["name"]: e for e in antwort.context["eintraege"]}
        self.assertEqual(eintrag["ows_gmlcache"]["dateien"], 2)
        self.assertEqual(eintrag["ows_gmlcache"]["bytes"], 1250)
        self.assertEqual(eintrag["ows_vektorcache"]["dateien"], 0)
        self.assertIn("ows_vektorcache", antwort.content.decode())

    def test_fehlendes_verzeichnis_ist_kein_fehler(self):
        """Noch nie ein GML gezeichnet: das Verzeichnis existiert nicht. Die
        Seite muss das als leer zeigen, nicht als 500."""
        shutil.rmtree(os.path.join(self.grund, "ows_sldcache"))
        antwort = self.client.get(SEITE)
        self.assertEqual(antwort.status_code, 200)
        eintrag = {e["name"]: e for e in antwort.context["eintraege"]}
        self.assertFalse(eintrag["ows_sldcache"]["existiert"])
        self.assertEqual(eintrag["ows_sldcache"]["dateien"], 0)

    def test_admin_index_verlinkt_die_obersicht(self):
        """Ohne Weg dorthin findet niemand das Modul. Der Admin-Index muss den
        Link zeigen."""
        antwort = self.client.get("/admin/")
        self.assertEqual(antwort.status_code, 200)
        self.assertIn(SEITE, antwort.content.decode())

    # --- Leeren -------------------------------------------------------------

    def test_alles_leeren_ohne_bestaetigung_loescht_nichts(self):
        """Das Häkchen ist keine Zierde: ohne Bestätigung bleibt der Bestand
        vollständig da."""
        self._datei("ows_gmlcache", "bplan_3_abc.gml")
        antwort = self.client.post(SEITE, {"verzeichnis": "ows_gmlcache",
                                           "aktion": "alles"})
        self.assertEqual(antwort.status_code, 200)
        self.assertEqual(len(os.listdir(os.path.join(
            self.grund, "ows_gmlcache"))), 1)

    def test_alles_leeren_mit_bestaetigung_wirkt(self):
        """Mit Häkchen sind die Dateien weg, das Verzeichnis bleibt — die
        Helfer schreiben es beim nächsten Zugriff ohnehin neu."""
        self._datei("ows_gmlcache", "bplan_3_abc.gml")
        self._datei("ows_gmlcache", "bplan_4_def.gml")
        self.client.post(SEITE, {"verzeichnis": "ows_gmlcache",
                                 "aktion": "alles", "bestaetigt": "1"})
        self.assertEqual(os.listdir(os.path.join(self.grund, "ows_gmlcache")), [])

    def test_unbekanntes_verzeichnis_wird_abgewiesen(self):
        """Was: verzeichnis=uploads bzw. ein Pfadtrick. Warum: die Namen kommen
        aus dem Formular und sind damit Client-Eingabe — die Oberfläche darf
        nicht alles löschen, was unter MEDIA_ROOT liegt. Erwartung: nichts ist
        weg, die Seite meldet die Abweisung."""
        fremd = os.path.join(self.grund, "plananhang")
        os.makedirs(fremd, exist_ok=True)
        self._datei("plananhang", "satzung.pdf", groesse=7)
        for name in ("plananhang", "../etc", "ows_gmlcache/../../etc", ""):
            antwort = self.client.post(SEITE, {"verzeichnis": name,
                                               "aktion": "alles",
                                               "bestaetigt": "1"})
            self.assertEqual(antwort.status_code, 200)
        self.assertTrue(os.path.exists(os.path.join(fremd, "satzung.pdf")))

    def test_symlink_ausserhalb_bleibt_unangetastet(self):
        """Ein Symlink im Cache-Verzeichnis zeigt auf eine Datei außerhalb von
        MEDIA_ROOT. Gelöscht wird nur, was wirklich in der Zwischenablage
        liegt — weder der Link noch sein Ziel dürfen verschwinden."""
        ziel = os.path.join(self.anderer, "wichtig.gpkg")
        with open(ziel, "wb") as datei:
            datei.write(b"y" * 40)
        os.symlink(ziel, os.path.join(self.grund, "ows_vektorcache", "plan.gpkg"))
        self._datei("ows_vektorcache", "echt.gpkg", groesse=5)
        eintrag = bestand("ows_vektorcache")
        self.assertEqual(eintrag["dateien"], 1, "der Symlink darf nicht zählen")
        anzahl, _ = leeren("ows_vektorcache")
        self.assertEqual(anzahl, 1)
        self.assertTrue(os.path.exists(ziel), "Ziel außerhalb gelöscht")

    def test_symlink_verzeichnis_wird_nicht_geloescht(self):
        """Ein Cache-Verzeichnis, das per Symlink nach außerhalb zeigt, wird
        gar nicht erst als Zwischenablage anerkannt — sonst löschte ein Knopf
        einen fremden Ordner."""
        shutil.rmtree(os.path.join(self.grund, "ows_vektorcache"))
        os.symlink(self.anderer, os.path.join(self.grund, "ows_vektorcache"))
        fremd_datei = os.path.join(self.anderer, "fremd.gpkg")
        with open(fremd_datei, "wb") as datei:
            datei.write(b"z" * 9)
        with self.assertRaises(ValueError):
            leeren("ows_vektorcache")
        self.assertTrue(os.path.exists(fremd_datei))

    # --- verwaiste Temp-Dateien --------------------------------------------

    def test_verwaistes_temp_gelege_wird_entfernt(self):
        """Ein Worker wurde beim Umwandeln getötet: bplan_3_x.gpkg.tmp999999
        bleibt liegen, weil die Aufräumschleifen der Helfer nur auf die
        Endung der Zieldatei hören. Der Temp-Knopf räumt auf, ohne die
        brauchbare .gpkg anzufassen."""
        waise = self._datei("ows_vektorcache", "bplan_3_abc.gpkg.tmp999999",
                            groesse=64, vor_alter_sekunden=7200)
        brauchbar = self._datei("ows_vektorcache", "bplan_3_abc.gpkg",
                                groesse=512)
        anzahl, _ = leeren("ows_vektorcache", nur_temp=True)
        self.assertEqual(anzahl, 1)
        self.assertFalse(os.path.exists(waise))
        self.assertTrue(os.path.exists(brauchbar))

    def test_frisches_temp_gelege_bleibt_liegen(self):
        """Unterhalb der Frist wird nichts angefasst: ein laufender Worker
        hält genau so eine Datei gerade offen, und das Löschen unter ihm weg
        ließe seinen os.replace fehlschlagen."""
        frisch = self._datei("ows_gmlcache", "bplan_9_abc.gml.tmp4711",
                             groesse=33,
                             vor_alter_sekunden=TEMP_MINDESTALTER_SEKUNDEN // 2)
        anzahl, _ = leeren("ows_gmlcache", nur_temp=True)
        self.assertEqual(anzahl, 0)
        self.assertTrue(os.path.exists(frisch))

    def test_temp_knopf_loescht_keine_normale_datei(self):
        """Der gefahrlose Knopf darf nur Gelege erwischen — die GML- und
        SLD-Dateien sind beim nächsten Aufruf sonst einfach weg."""
        normal = self._datei("ows_gmlcache", "bplan_3_abc.gml", groesse=120,
                             vor_alter_sekunden=99999)
        anzahl, _ = leeren("ows_gmlcache", nur_temp=True)
        self.assertEqual(anzahl, 0)
        self.assertTrue(os.path.exists(normal))

    # --- Kleinigkeiten ------------------------------------------------------

    def test_menschen_groesse(self):
        """Die Volumen-Spalte soll lesbar sein, nicht 1782576 — und deutsch,
        also mit Komma (AGENTS.md 5.1 warnt nur vor lokalisierten TECHNISCHEN
        Zahlen, eine Volumen-Angabe ist keine)."""
        self.assertEqual(menschen_groesse(512), "512 B")
        self.assertEqual(menschen_groesse(2048), "2,0 kB")
        self.assertEqual(menschen_groesse(5 * 1024 * 1024), "5,0 MB")
        self.assertEqual(menschen_groesse(0), "0 B")
