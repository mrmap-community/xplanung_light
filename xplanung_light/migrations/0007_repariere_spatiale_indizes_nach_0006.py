"""Repariert die räumlichen Indizes, die der vorherige Punkt still zerstört hat.

Hintergrund (gemessen 21.12.2026, Django 5.2, frische Spatialite-Bank):
`0006_bplan_xplan_gml_metadata_fplan_xplan_gml_metadata_and_more` ergänzt an
BPlan, FPlan und ihren Historientabellen das JSONField `xplan_gml_metadata` —
nicht nullbar, mit `default=list`. Für eine solche Spalte kann SQLite kein
einzelnes `ADD COLUMN` machen; der Schema-Editor baut die ganze Tabelle neu
(Kopie anlegen, umhängen, umbenennen) — und dabei verliert die Geometriespalte
ihren R-tree: `spatial_index_enabled` steht danach auf 0, obwohl
`spatial_index=True` am Feld steht. Nachgemessen auf einer frisch migrierten
Bank: alle vier `geltungsbereich`-Spalten (bplan, fplan und beide Historien)
standen auf 0. `makemigrations` zeigt das nie an, weil der Punkt kein
Geometriefeld beschreibt. Nachteil im Betrieb: MapServer zeichnet leere Karten,
ohne dass ein Fehler fällt (derselbe Schaden wie bei `0003` und #34, nur durch
eine AddField-Migration statt ein AlterField).

Der Reparaturpunkt `0002_spatiale_indizes` kann das nicht abfangen — er läuft
vor `0006` und sieht den Schaden noch nicht. Also gehört nach jede Migration,
die per AlterField oder per AddField mit nicht-nullbarem Vorgabewert eine
Tabelle mit Geometriespalte neu baut, ein eigener Reparaturschritt. Die Suite
erwischt ein Vergessen: `test_spatial_index.RaumindexNachMigrationslaufTests`
prüft auf der frisch migrierten Testbank, dass jede Geometriespalte einen
lebenden Index hat — ein fehlender Punkt macht die Suite rot.

Warum der Code wieder im Helper liegt und nicht als SQL hier: steht in
`0002_spatiale_indizes` — Spatialite muss vor dem Anlegen aufräumen und danach
Markierung, Füllung und Auslöser nachprüfen; ein nur markierter, leerer Index
ist schlimmer als kein Index. Für PostGIS ist der Punkt ein Sicherheitsnetz
ohne Wirkung, wenn alles stimmt (dort baut `ADD COLUMN` die Tabelle nicht neu).
"""

from django.db import migrations


def setze_spatiale_indizes(apps, schema_editor):
    """
    Läuft die Helper-Funktion, nicht eine SQL-Abschrift hier.

    Der Helper prüft pro Spalte den tatsächlichen Zustand und legt nur an, was
    fehlt — der Punkt ist damit beliebig oft wiederholbar (idempotent).
    """
    from xplanung_light.helper.spatial_index import repariere_spatiale_indizes
    repariere_spatiale_indizes(using=schema_editor.connection.alias)


def keine_rueckwaendreparatur(apps, schema_editor):
    """
    Rückwärts wird nichts zurückgenommen.

    Ein angelegter Index stört nicht; ihn im Zuge einer Zurücknahme wieder zu
    entfernen wäre der größere Schaden.
    """


class Migration(migrations.Migration):

    dependencies = [
        ("xplanung_light",
         "0006_bplan_xplan_gml_metadata_fplan_xplan_gml_metadata_and_more"),
    ]

    operations = [
        migrations.RunPython(setze_spatiale_indizes, keine_rueckwaendreparatur),
    ]
