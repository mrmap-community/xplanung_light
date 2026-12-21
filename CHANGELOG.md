# Änderungsliste

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
Nummern nach [Semantic Versioning](https://semver.org/language/de/).

Die Abschnitte `Added`, `Changed`, `Fixed`, `Removed` beschreiben, was sich für
Betrieb und Bedienung ändert — nicht, welche Dateien angefasst wurden. Neue
Settings, neue Kommandos, geändertes Verhalten und Hinweise für das Update gehören
hierher. Das Verfahren steht in `RELEASING.md`.

## [Unreleased]

### Added

- **Vollvektorieller Plan-OWS**: zusätzliche OWS-Endpunkte pro Plan
  (`/bplan/<pk>/ows/`, `/fplan/<pk>/ows/`). Pläne mit öffentlichem
  XPlanung-GML-Anhang bekommen einen eigenen WMS, der die Objektarten des
  GML mit den mitgelieferten SLD-Dateien zeichnet. Die Ebenen werden
  dynamisch aus dem GML gebaut — nur Objektarten mit Geometrie, Features
  und Zeichenvorschrift erscheinen; ein Plan ohne renderbares GML antwortet
  mit 404, statt einen leeren Dienst zu publizieren. Für die Darstellung
  wird das GML einmal in eine GeoPackage-Zwischenablage
  (`MEDIA_ROOT/ows_vektorcache`) umgewandelt und mit deren Raumindex
  gezeichnet (gemessen ~100x schneller bei 18-MB-Dateien); ohne `ogr2ogr`
  oder bei Fehlern zeichnet der Dienst direkt aus dem GML. Das `MEDIA_ROOT`
  muss beschreibbar sein (ausserdem legt OGR einen `.gfs`-Schema-Cache
  neben die GML-Datei). Die Plan-Detailseite
  verlinkt den Dienst, wenn er verfügbar ist.
- **SLD-Dateien fuer die vollvektoriellen Plaene** unter
  `xplanung_light/mapserver/sld/`: aus den SE-Dateien des XPlanBox-Projekts
  erzeugte Styles fuer 278 Objektarten (Sammeldatei `xplanung.sld` plus je
  Planart `bp/fp/lp/rp/so.sld`), zugehoerige SVG-/PNG-Symbole, der Konverter
  `se_nach_sld.py` fuer spaetere Katalog-Updates und ein Umwandlungsbericht.
  Einbindung ueber `STYLEITEM "sld://…"` im mapfile; die Doku
  (Diskussionsseite) beschreibt die zwei gemessenen MapServer-Fallen bei
  NamedLayer-Auswahl und `sld_external_graphic`-VALIDATION.
- **Dritter Zeichnungsstil `qml` fuer den vollvektoriellen Plan-OWS**:
  `/bplan/<pk>/ows/qml/` und `/fplan/<pk>/ows/qml/` zeichnen aus den
  QGIS-Zeichenvorschriften des xplan-reader — inklusive der Planzeichen und
  der Zeichenabstaende entlang von Linien, die weder das SLD noch die
  SE-Vorlagen der XPlanBox hergeben. Uebersetzt werden 176 Objektarten,
  756 Regeln und 40 SVG-Planzeichen aus 281 QML-Dateien; die erzeugten
  CLASS-Dateien liegen im Repo (`xplanung_light/mapserver/qml_klassen/`),
  zur Laufzeit wird niemals QML gelesen. Objektarten ohne Vorlage und
  Vorlagen ohne zeichenbare Regel zeichnen in einer Grunddarstellung.
  **Der Stil ist nicht standardmaessig aktiv**: er wird angeboten, wenn
  `XPLANUNG_LIGHT_CONFIG['plan_ows_styles']` um `'qml'` ergaenzt wird; ohne
  Stilangabe bedient der erste Eintrag der Liste. Die QML-Quelldateien des
  xplan-reader (GPL v3) sind nicht im Repo — fuer einen
  Neuberechnungslauf entpackt man das Plugin-Archiv und uebergibt seinen
  `styles`-Ordner an `mapserver/qml_klassen/qml_nach_mapfile.py`. Die
  erzeugten Dateien tragen einen Herkunftsvermerk auf die Vorlagen.

### Fixed

- **Raumindex-Reparatur nach der GML-Metadaten-Migration**: der Punkt
  `0007_repariere_spatiale_indizes_nach_0006` holt die R-trees zurück, die
  `0006` (AddField `xplan_gml_metadata`) still zerstört hat. Für eine
  nicht-nullbare Spalte mit Vorgabewert baut SQLite die Tabelle komplett neu —
  danach stand `spatial_index_enabled` an `geltungsbereich` von BPlan, FPlan
  und beiden Historientabellen auf 0, ohne dass `makemigrations` etwas zeigte;
  MapServer zeichnete leere Karten. Bestandsinstallationen nehmen den Punkt
  einfach mit (`migrate`), der Helper ist idempotent. Regel fürs Team: nach
  jeder Migration, die per AlterField **oder** AddField mit nicht-nullbarem
  Vorgabewert eine Tabelle mit Geometriespalte neu baut, gehört ein eigener
  Reparaturschritt (Wächter:
  `test_spatial_index.RaumindexNachMigrationslaufTests`).

## [1.0.0] – 2026-12-02

Die erste nummerierte Veröffentlichung mit Tag. Der Abschnitt fasst die Zeit seit
0.3.0 zusammen; für die Fassungen davor ist keine Änderungsliste überliefert.

### Added

- Neue App **`pdfcompress`**: PDF-Komprimierung über die Route `/pdf/`. Die
  Arbeit läuft im Hintergrund mit **django-q2** (ORM-Broker) — im
  Produktivbetrieb wird dafür ein Arbeiterdienst (`manage.py qcluster` als
  systemd-Unit) gebraucht. Auf dem Rechner muss **Ghostscript** installiert
  sein. Die Auslieferung der fertigen Dateien prüft die Zugehörigkeit; ein
  fehlender Report beantwortet die Download-Route mit 404 statt mit einer
  Serverseite.
- **Systemprüfungen für den Produktivbetrieb** (`xplanung_light/checks.py`):
  unsicherer Sitzungs­schlüssel (E001), `MEDIA_ROOT` im Projektbaum bzw. ohne
  absoluten Pfad (E002/W001), CORS-Standard (W003), Datenbankzugang ohne
  libpq-Dienst (W004). Mitlaufende Vorlage: `komserv/settings/prod.example.py`,
  README-Kapitel „Produktion härten".
- **Räumliche Indizes**: Helper `helper/spatial_index.py`, Kommando
  `manage.py repariere_spatiale_indizes [--pruefen]` (Exit 1 bei defektem
  Index — nach jedem Rücksichern fahren) und Reparaturschritte als
  Migrationen `0002_spatiale_indizes` und `0004_repariere_spatiale_indizes`.
  Rückfallprüfung in der Suite: jede AlterField-Migration an einer
  Geometriespalte braucht einen eigenen Reparaturschritt.
- Kommando **`manage.py versionsstand`** (auch `--json`) und View `/version/`:
  Softwarestand, Git-Revision, Datenbank, GDAL, GEOS, MapServer-Bau und offene
  Migrationen auf einen Blick — die Ausgabe gehört in jede Betriebsfehlermeldung.
- Doku-Seite „Architekturdiagramme" (`operation/architektur`) mit
  `sphinxcontrib-mermaid` (nur `docs/requirements.txt`; fehlt das Paket, bleibt
  der bekannte Doku-Bau) — die Diagramme bleiben Text und sind reviewbar.
- Doku in **Fassungen nebeneinander** (`sphinx-multiversion`,
  `docs/build-versionen.sh`): `latest` von `master` und die Fassung je Tag.
- Kapitel **Produktivbetrieb** und **Sicherung und Rücksicherung** in der Doku.
- Obergrenzen gegen Ausuferung: `XPLANUNG_LIGHT_CONFIG['getfeatureinfo_max_plaene']`
  (Standard 50) klammert `FEATURE_COUNT`; Listenaggregate rechnen nur noch bis
  `extent_berechnung_max_plaene` (5000, 0 = nie).
- Stilparametrisierung: `XPLANUNG_STYLE` mit Assets unter
  `static/style/<style>/` und Context-Processor `style_static_prefix`;
  HTML-Varianten einzelner Stile über `templates/style/<style>/` ergänzbar.
- Alle JavaScript-/CSS-Bibliotheken werden **lokal ausgeliefert**
  (`xplanung_light/static/vendor/…` samt Lizenzdatei) — keine CDN-Bindungen
  mehr (grundrechts-/datenschutzfreundliche Auslieferung).
- Formulare für TÖB-Beiträge: TÖB-Reporter können eigene TÖB-Stellen zuweisen;
  Befundliste und Benachrichtigungsprotokolle der Trägerbeteiligung ergänzt.

### Changed

- **Logout nur noch als POST.** `LogoutView` lehnt GET seit Django 5 mit 405
  ab; der Abmeldeknopf ist jetzt ein POST-Formular (auch im Modern-Menü
  sichtbar). Eigenbau-Links `?action=logout` ins Leere führen seitdem —
  Anpassung eigener Templates nötig.
- Die **Versionsnummer steht an einer Stelle** (`xplanung_light/__init__.py`);
  Einstellungen und Sphinx-Doku lesen sie von dort, `publiccode.yml` wird
  nachgezogen und von der Suite auf Gleichstand geprüft. Die Sphinx-Doku zeigt
  erstmals eine Versionsnummer (Seitenkopf, Titel, Metadaten).
- Die **Migrationshistorie** der Fassung 0.x (94 Punkte) ist vor dem ersten Tag
  zu `0001_initial` plus `0002_spatiale_indizes` neu geschnitten.
  **Update für bestehende Banken:** App-Zeilen aus `django_migrations` nehmen
  und `manage.py migrate --fake-initial` laufen lassen — die Befehlsfolge
  (Sicherung vorher) steht in `RELEASING.md`. Frische Banken sind deutlich
  schneller gebaut: 117 → 36 s (Spatialite), 54 → 16 s (PostGIS).
- **Kartenanfragen ohne Bankpasswort im Mapfile:** auf PostGIS wird der
  libpq-Dienst durchgereicht (`service=…`), notfalls eine Verbindung ohne
  leere Felder gebaut, damit `.pgpass` greift. Die Deployment-Prüfung `W004`
  meldet Produktion mit Passwort in den Einstellungen.
- **Beteiligungslisten deutlich schneller** (Trefferzahl aus dem View-Kontext,
  TÖB-Einschränkung als ausgerechnete Zahlliste vor den Annotationen):
  Reporterliste 8,7 s → 0,43 s, Reporter mit 40 TÖB-Units 65,8 s → 4,0 s.
- GML-Importe **streichen eine mitgeführte Tiefenachse** (`srsDimension="3"`)
  vor dem Speichern — die Geometriespalten sind zweidimensional; beide
  Importwege (Einzeldatei und Archiv) behandeln das jetzt gleich.
- `base.py` liefert ein leeres `REQUESTS_PROXIES` (kein kaputter
  Platzhalter-Proxy mehr); `dev.example.py` liegt als Vorlage bei.
- Suite auf **beiden Triebwerken** lauffähig (Spatialite und PostGIS,
  Runner-Exit 0) und OWS-Tests backendfest gemacht.

### Fixed

- Der **Abmeldeknopf funktionierte nicht mehr** (Django 5: GET auf
  `LogoutView` gibt 405 zurück) — Abmeldung läuft über POST-Formular.
- Die **Bürgerliste der Bauleitpläne** konnte mit einer 500er-Seite enden, wenn
  ein Plan ohne Gebietskörperschaft verlinkt wurde (leeres Aggregat-Element
  mit `id: None`).
- Organisationen **ohne Bebauungsplan** riefen im OGC-Endpunkt eine 500er-Seite
  auf (Mapfile-Rückgabe hing an einer `if`-Einrückung; über leerer Ebene wurde
  `str(None)` als Geometrie übergeben).
- Technisch formatierte Ausgaben (WMS-`BBOX`, `gco:Decimal`, `gml:lowerCorner`)
  waren bei deutscher Lokalisierung mit Komma geschrieben und damit invalid —
  betroffen waren sieben Templates; sie sind jetzt mit `{% localize off %}`
  geschützt.
- Speichern der Rollen in der Nutzer-Organisationsverwaltung löste eine 500er-
  Seite aus (`UserOrganizationFormRoles.save()` fehlte); das Löschen einer
  Beteiligung ließ die Historiensätze stehen (das `delete()`-Override lief seit
  Django 4.0 nie mehr an).
- Der Download eines **fehlenden PDF-Reports** antwortet mit 404 statt mit
  `FileNotFoundError` (500er-Seite) oder — je nach Storage-Treiber — mit einer
  Erfolgsmeldung für eine nie gelieferte Datei.
- Mehrere Scheintests sind echte Tests geworden (Formular-POSTs liefen nie
  durch die View), darunter Passwort-Reset, Profil-Update und die
  Stellungnahme-Create-/Update-Prüfungen.

### Removed

- Die Migrationspunkte `0002`…`0094` der Fassung 0.x. Ihre Wirkung liegt
  geschlossen in `0001_initial`; die alte Historie liegt unverändert im Tag
  `migrations-vor-v1-reset`.
- `requirements_deb13.txt` — nur noch `requirements.txt` (Django 5.2, Leitpfad
  Debian 13 mit Python 3.13).

## [0.3.0] und früher

Für die Fassungen vor 1.0 ist keine Änderungsliste überliefert. Die Nummern
standen nur in den Einstellungen und wurden überholt, ohne dass `publiccode.yml`
nachgezogen war; eine nachträgliche Liste wäre erfunden.
