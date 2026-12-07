##############
Schnittstellen
##############

Unter **Liste / Übersicht** werden die wichtigsten Informationen für die einzelnen Gebietskörperschaften tabellarisch angezeigt.
Die Spalte **Auskunft** verlinkt auf die automatisch generierte Online-Auskunft für die jeweilieg Gebietskörperschaft.

.. image:: ../media/xplanung_light_liste_uebersicht.png  

********
Auskunft
********

(Demo-Daten der Stadt Neustadt a. d. W.)

.. image:: ../media/xplanung_light_auskunft_neustadt.png 

***************************
WebMapService-Schnittstelle
***************************

============
Capabilities
============

Auszug aus dem Capabilities-Dokument mit Metadaten am jeweiligen Layer (GDI-DE/INSPIRE Vorgabe)

.. image:: ../media/xplanung_light_auszug_wms_neustadt.png 

====================
WMS im GeoPortal.rlp
====================

.. image:: ../media/xplanung_light_wms_neustadt_geoportal.png 

=================
WMS im Mapbender4
=================

Im folgenden Beispiel ist auch die Sachdatenabfrage dargestellt. Hier wird 
bei der Rückgabe der HTML-Seite über die WMS GetFeatureInfo Operation die Detailansicht aus dem Verwaltungssystem genutzt.

.. image:: ../media/xplanung_light_wms_neustadt_mapbender4.png 

*****************************************
OGC Schnittstellen für Pläne im Verfahren
*****************************************

Für die Pläne, die sich in einem Beteiligungsverfahren befinden, gibt es eine eigene WMS/WFS Schnittstelle

.. image:: ../media/xplanung_light_wms_offenlagen_geoportal.png

=====================================
Die Schnittstelle bedient zwei Ebenen
=====================================

``offenlagen``
    Die Geltungsbereiche als Umring, ein Eintrag je Verfahren (Ebentitel
    „Bauleitpläne im Verfahren"). Wer an einem Plan zwei Verfahren laufen hat, erscheint
    hier zweimal.

``offenlagen_cluster``
    Punkte in der Mitte der Geltungsbereiche, einer je Plan. Diese Ebene ist immer aktiv
    und im Capabilities-Dokument nicht aufgeführt — ``STATUS DEFAULT`` und
    ``ows_enable_request`` ``'!GetCapabilities'`` in
    ``xplanung_light/mapserver/mapfiles/beteiligungen.map``.

=============================
Pointsymbole werden gebündelt
=============================

Punkte, die auf dem Schirm weniger als 20 Pixel auseinanderliegen (``CLUSTER MAXDISTANCE
20``, ``REGION "ellipse"``), zeichnet MapServer als ein einziges Symbol. Die Ziffer in
dem Symbol ist die Zahl der Pläne, die in diesem Bündel stecken: ``LABELITEM
Cluster_FeatureCount`` und der Beschriftungstext ``#[Cluster:FeatureCount]``. Auch ein
Plan für sich trägt eine Ziffer, die 1.

Gemessen an einem Datensatz mit sieben Verfahren an sechs Plänen, davon einer ohne
gefüllten Geltungsbereich — die Punktebene liefert sechs Zeilen, gezeichnet werden fünf
Punkte:

* Weite Ansicht (300 × 300 Bildpunkte auf einen Ausschnitt von 6° × 4°): **zwei**
  Symbole. Die vier Bonner Punkte stecken in einem Bündel (Ziffer 4), der Münchner Punkt
  steht allein (Ziffer 1).
* Nahe Ansicht (300 Bildpunkte für 0,09° × 0,1°): weiterhin **zwei** Symbole. Die drei
  Bonner Ost-Pläne haben denselben Mittelpunkt und bleiben deshalb zusammengefasst, wie
  weit auch immer man heranzoomt; gelöst wird nur, was mehr als 20 Pixel auseinanderliegt.

Die Zahl der Punkte hängt damit vom Ausschnitt und von der Form der Geltungsbereiche ab
und ist keine Zahl, die mit der Liste der Beteiligungsverfahren vergleichbar wäre. Wer die
tatsächliche Zahl ablesen will, zählt die Ziffern der Symbole zusammen.

===========================
Zwei Zahlen, zwei Einheiten
===========================

Die Liste der Beteiligungsverfahren zählt *Verfahren*, die Punktebene der Karte zählt
*Pläne*: die Ebene vereinigt die Verfahren desselben Plans auf einen Punkt, weil ihre
Spalten — Geometrie, Plan-Kennung, Basis-URI — für beide Verfahren gleich sind und die
UNION ohne ``ALL`` bildet. Im gemessenen Datensatz sind es sieben Verfahren an sechs
Plänen; die Liste weist beide Zahlen aus: „Anzahl: 7 Verfahren (6 Pläne)". Die
Polygonebene dagegen führt die Datumsfelder des Verfahrens in ihrer Auswahl und
liefert deshalb eine Zeile je Verfahren.

Drei Ränder gehören zu dem Bild:

* Ein Verfahren, das heute endet, ist auf beiden Seiten zu sehen. Die Ebenen rechnen,
  ebenso wie die Listen, mit dem Stichtag aus Django (``timezone.localdate()``) und nicht
  mit ``now()`` der Bank.
* Ein Plan ohne gefüllten Geltungsbereich läuft in der Abfrage mit — die Punktebene liefert
  einen leeren Punkt, die Polygonebene ein leeres Rechteck. An ihm zeichnet MapServer
  nichts, es fehlt also ein Symbol, ohne dass die Liste kürzer wird.
* Der WFS unterscheidet Bebauungs- und Flächennutzungspläne über eine eigene
  Schlüsselspalte mit Präfix: die Objekt-Kennungen lauten ``offenlagen.bplan_7`` und
  ``offenlagen.fplan_7``, obwohl beide Tabellen ihre Nummer für sich vergeben. 
