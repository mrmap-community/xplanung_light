==========================
Diskussion / Offene Punkte
==========================

------------------------------------
Rendering der vollvektoriellen Pläne
------------------------------------

Hintergrundinformationen
^^^^^^^^^^^^^^^^^^^^^^^^

Aktuell werden vollvektorielle Pläne nur rudimentär visualisiert. Um diese Pläne halbwegs ordentlich
darstellen zu können, muss man eine einheitliche Zeichenvorschrift haben.
Diese liegt derzeit nicht vor. 

Im XPlanBox-Projekt gibt es SE-Dateien, die vom Deegree-Server genutzt werden, um die
Zeichenvorschrift abzubilden: 
https://gitlab.opencode.de/diplanung/ozgxplanung/-/tree/main/xplan-webservices/xplan-webservices-workspaces/src/main/workspace/styles/xplansyn/default?ref_type=heads

Das QGIS-Plugin XPlanReader benutzt hierzu qml-Files:
https://github.com/kreis-viersen/xplan-reader/tree/main/styles

Das ist alles noch **WIP**.

In der GDI-DE-Registry findet sich ein Verzeichnis mit SLD-Dateien aus dem Jahr 2024:
https://repository.gdi-de.org/style/de.xleitstelle.xplanung/

Auch diese stellen nur einen kleinen Teil der benötigten standardisierten Styles zur Verfügung.


Umsetzung mit mapserver
^^^^^^^^^^^^^^^^^^^^^^^

Konfiguration
"""""""""""""
Im optimalen Fall kann man die GML-Dateien direkt mit einer Rendering-Engine visualisieren.
Bei XPlanung-light bietet sich hierzu die Nutzung des integrierten Mapserver an.
Ab der Version 8.2 kann man in den mapfiles Pfade zu SLD-Dateien und Symbolen angeben. 
Der Mapserver löst die Infomationen auf und wendet die Styles direkt auf die jeweiligen Layer an.

Beispielplan: https://opendata-duisburg.de/sites/default/files/780%20Alt-Hamborn.gml

Lokale Ablage der SLDs aus der GDI-DE-Registry

.. code-block:: shell
   
   wget -r https://repository.gdi-de.org/style/de.xleitstelle.xplanung/

.. note::

   Auszug aus einem mapfile mit SLD-Referenz:

   .. code-block:: cfg

      MAP
        # ...
        WEB
          METADATA
            "wms_enable_request" "*"
          END
          # Das Muster prueft den ROHEN xlink:href-Wert der ExternalGraphic
          # (z. B. "symbols/RROP/RROP_S_Wassersport.svg"), nicht den
          # aufgeloesten Pfad — und es MUSS im WEB-Block des MAP stehen,
          # ein VALIDATION auf Layer-Ebene wird nicht gelesen (gemessen
          # MapServer 8.4).
          VALIDATION
            "sld_external_graphic" "^symbols/[a-zA-Z0-9_\-\.\/]+\.(png|jpg|svg)$"
          END
        END
        # ...
        LAYER
          NAME "BP_StrassenVerkehrsFlaeche"
          TYPE POLYGON
          CONNECTIONTYPE OGR
          CONNECTION "/opt/mapserver/data/780_Alt-Hamborn.gml"
          DATA "BP_StrassenVerkehrsFlaeche"
          METADATA
              WMS_TITLE       "BP_StrassenVerkehrsFlaeche"
              WMS_SRS         "EPSG:25832"
              WMS_ABSTRACT    "Testpolygon"
              "wms_extent"    "344972.646 5706529.6654 345513.2002 5706833.653"
          END
          PROJECTION
              "init=epsg:25832"
          END
          STYLEITEM "sld:///opt/mapserver/data/repository.gdi-de.org/style/de.xleitstelle.xplanung/index.sld"
          CLASS
              NAME "BP_StrassenVerkehrsFlaeche"
              STYLE
                  OUTLINECOLOR 0 255 0 
                  WIDTH 2 
              END 
          END
      END

.. warning::

   Zwei Probleme bei ``STYLEITEM "sld://"`` (MapServer 8.4):

   1. **Layer-Auswahl über den NamedLayer-Namen.** MapServer wählt den
      ``<sld:NamedLayer>`` dessen ``<sld:Name>`` dem Layernamen entspricht;
      die Namen der ``FeatureTypeStyle`` spielen keine Rolle. Passt kein Name,
      wird der erste NamedLayer benutzt — und dann bekommen *alle* Layer *alle*
      Regeln des Files gestapelt, das zuletzt Gezeichnete bestimmt das Bild.
      Ein SLD mit vielen Objektarten muss deshalb pro Objektart einen eigenen
      NamedLayer fuehren (so liefern es die mitgelieferten Dateien).
   2. **Fehlende ExternalGraphic bricht die ganze Anfrage ab.** Verweist ein
      ``xlink:href`` auf eine fehlende Datei, scheitert die GetMap-Anfrage mit
      einer Web-Application Error — nicht nur der betroffene Layer fehlt.
      Der Regressionstest ``tests/test_sld_dateien.py`` prueft alle Verweise.

Mitgelieferte SLD-Dateien
"""""""""""""""""""""""""

Da die SLD-Dateien der GDI-DE-Registry nur einen kleinen Teil der Objektarten
abdecken, liegen im Repo unter ``xplanung_light/mapserver/sld/`` aus den
SE-Dateien des XPlanBox-Projekts erzeugte SLD-Dateien bei:

* ``xplanung.sld`` — Sammeldatei mit allen 278 Objektarten der Planarten
  BPlan, FPlan, LPlan, RPlan und SO (je Planart ein ``NamedLayer``),
* ``bp.sld``, ``fp.sld``, ``lp.sld``, ``rp.sld``, ``so.sld`` — dasselbe nach
  Planarten getrennt,
* ``symbols/`` — die zugehoerigen SVG-/PNG-Symbole aus dem XPlanBox-Projekt
  (Lizenz: AGPL v3, lat/lon gesellschaft für raumbezogene
  Informationssysteme mbH — Herkunftsvermerk in den Dateien belassen),
* ``se_nach_sld.py`` — der Konverter, mit dem die Dateien nach
  Katalog-/Stil-Updates neu erzeugt werden koennen,
* ``UMWANDLUNGSBERICHT.txt`` — mitgelieferte Naeherungen und die 12
  Objektarten ohne nutzbare Regel (reine Deko-Vorlagen wie ``XP_LTO``).

Einbindung im mapfile (Pfade an die eigene Installation anpassen):

.. code-block:: cfg

   STYLEITEM "sld:///pfad/zum/projekt/xplanung_light/mapserver/sld/xplanung.sld"

Darstellung des Beispielplans 780 Alt-Hamborn mit diesen SLD-Dateien:

.. image:: ../media/xplan_sld_vollvektoriell.png

Bewusste Näherungen der Umwandlung (Details in ``UMWANDLUNGSBERICHT.txt``
und in der Kopfzeile des Konverters):

* Attributfilter der SE-Regeln (``xplan:typ``, ``xplan:stylesheetId``, …)
  entfallen — diese deegree-internen Felder existieren nicht in den
  OGR-GML-Attributen, die MapServer verwendet. Pro Objektart wird die erste
  Regel mit nutzbaren Symbolizierern dargestellt.
* ``GraphicStroke`` (Rand-Schraffuren), ``sed:PerpendicularOffset`` und die
  TextSymbolizer der SE-Dateien (leere Etiketten, Text zieht deegree aus
  ``xplan:schriftinhalt``) entfallen.
* SE-Strichbreiten stehen in Metern und wären im WMS in 25832 unsichtbar;
  sie werden auf 1..10 px begrenzt.

Implementierte Darstellungsvarianten
""""""""""""""""""""""""""""""""""""

In XPlanung-light sind aktuell vier verschiedene Varianten implementiert um die vollvektoriellen XPlan-Dokumente
über eine WMS-Schnittstelle objektartensepariert zu visualisieren:

.. mermaid::
  :config: {"layout": "elk", "theme": "redux-color"}

  flowchart TD

  subgraph Flow1 ["XPlanBox - Umsetzung"]
      A[XPlanBox-SE-Files]
      A -->|"./mapserver/sld/se_nach_sld.py"| C["SLD ./mapserver/sld/*"]
      A -->|"./mapserver/sld/se_nach_mapfile.py"| D["Mapfiles ./mapserver/se_klassen/*"]
      A -->|"./mapserver/sld/se_nach_sld.py"| N["Symbols ./mapserver/sld/symbols/*"]
      D -->H["{bplan|fplan}/{id}/ows/mapfile/?"]
      C -->G["{bplan|fplan}/{id}/ows/sld/?"]
  end

  subgraph Flow2 ["QGIS-XPlan-Reader - Umsetzung"]

      B[QGIS XPlan-Reader qml-Files]
      B -->|./mapserver/qml_klassen/qml_nach_mapfile.py| E["Mapfiles ./mapserver/qml_klassen/*"]
      B -->|./mapserver/qml_klassen/qml_nach_mapfile.py| P["Symbols ./mapserver/qml_klassen/symbole/*"]
      B -->|"./mapserver/qml_sld/qml2sld.py"| F["SLD ./mapserver/qml_sld/*"]
      B -->|"./mapserver/qml_sld/qml2sld.py"| O["Symbols ./mapserver/qml_sld/symbole/*"]
      E -->I["{bplan|fplan}/{id}/ows/qml/?"]
      F -->J["{bplan|fplan}/{id}/ows/qmlsld/?"]
  end

  Flow1~~~Flow2
 
Beispielbilder
++++++++++++++

Hier die Darstellung eines FNP aus Wuppertal (XPlanung 5.2) über die verschiedenen Renderverfahren

1. sld (se2sld)

  .. image:: ../media/sld.png

2. mapfile (se2mapfile)

  .. image:: ../media/mapfile.png

3. qml (qml2mapfile)

  .. image:: ../media/qml.png

4. qmlsld (qml2sld)

  .. image:: ../media/qmlsld.png


Weitere Hinweise
""""""""""""""""

* Für einen SE-Parser kam **Geostyler-cli** https://github.com/geostyler/geostyler-cli
  nicht in Frage — er beherrscht SE 1.1 nicht

* Optional: Definition eigener Styles für die jeweiligen Layer - das sind sehr viele ;-)
