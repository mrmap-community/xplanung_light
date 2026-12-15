<?xml version="1.0" encoding="UTF-8"?>
<!-- Aus SE (XPlanBox, deegree) erzeugt mit se_nach_sld.py — Naeherung,
     siehe Kopfzeile des Werkzeugs. Lizenz der Vorlagen: AGPL v3 (lat/lon). -->
<sld:StyledLayerDescriptor version="1.1.0"
    xmlns:sld="http://www.opengis.net/sld"
    xmlns:ogc="http://www.opengis.net/ogc"
    xmlns:xlink="http://www.w3.org/1999/xlink">
  <sld:NamedLayer>
    <sld:Name>SO_Baubeschraenkung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Baubeschraenkung</sld:Name>
        <sld:FeatureTypeName>SO_Baubeschraenkung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_baubeschraenkung</sld:Name>
          <sld:Title>SO: Baubeschraenkung Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">4 2</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Bauverbotszone</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Bauverbotszone</sld:Name>
        <sld:FeatureTypeName>SO_Bauverbotszone</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_bauverbotszone</sld:Name>
          <sld:Title>SO: Bauverbotszone Flaeche</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Bereich</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Bereich</sld:Name>
        <sld:FeatureTypeName>SO_Bereich</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_bereich</sld:Name>
          <sld:Title>SO: Bereich</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Bodenschutzrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Bodenschutzrecht</sld:Name>
        <sld:FeatureTypeName>SO_Bodenschutzrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_bodenschutzrecht</sld:Name>
          <sld:Title>SO: Bodenschutzrecht Flaeche</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Denkmalschutzrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Denkmalschutzrecht</sld:Name>
        <sld:FeatureTypeName>SO_Denkmalschutzrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_denkmalschutzrecht</sld:Name>
          <sld:Title>SO: Denkmalschutzrecht Flaeche</sld:Title>
          <sld:MaxScaleDenominator>2500</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">2.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">0.2 5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Festpunkt</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Festpunkt</sld:Name>
        <sld:FeatureTypeName>SO_Festpunkt</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_festpunkt</sld:Name>
          <sld:Title>SO: Festpunkt</sld:Title>
          <sld:MaxScaleDenominator>2500</sld:MaxScaleDenominator>
          <sld:PointSymbolizer>
            <sld:Graphic>
              <sld:Mark>
                <sld:WellKnownName>circle</sld:WellKnownName>
                <sld:Fill>
                  <sld:CssParameter name="fill">#ff4444</sld:CssParameter>
                  <sld:CssParameter name="fill-opacity">0</sld:CssParameter>
                </sld:Fill>
              </sld:Mark>
              <sld:Size>4.0</sld:Size>
            </sld:Graphic>
          </sld:PointSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Forstrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Forstrecht</sld:Name>
        <sld:FeatureTypeName>SO_Forstrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_forstrecht</sld:Name>
          <sld:Title>SO: Forstrecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#1aa600</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1.0</sld:CssParameter>
            </sld:Fill>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Gebiet</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Gebiet</sld:Name>
        <sld:FeatureTypeName>SO_Gebiet</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_gebiet</sld:Name>
          <sld:Title>SO: Gebiet</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Gelaendemorphologie</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Gelaendemorphologie</sld:Name>
        <sld:FeatureTypeName>SO_Gelaendemorphologie</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_gelaendemorphologie</sld:Name>
          <sld:Title>SO: Gelaendemorphologie - Terrassenkante</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#ff3333</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Gewaesser</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Gewaesser</sld:Name>
        <sld:FeatureTypeName>SO_Gewaesser</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_gewaesser</sld:Name>
          <sld:Title>SO: Gewaesser Flaeche</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#99D9E8</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1.0</sld:CssParameter>
            </sld:Fill>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Grenze</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Grenze</sld:Name>
        <sld:FeatureTypeName>SO_Grenze</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_grenze</sld:Name>
          <sld:Title>SO: Bundesgrenze</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#ff0000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">4.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">6 2 2 2</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Luftverkehrsrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Luftverkehrsrecht</sld:Name>
        <sld:FeatureTypeName>SO_Luftverkehrsrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_luftverkehrsrecht</sld:Name>
          <sld:Title>SO: Luftverkehrsrecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#ffffff</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1</sld:CssParameter>
            </sld:Fill>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Plan</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Plan</sld:Name>
        <sld:FeatureTypeName>SO_Plan</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_plan</sld:Name>
          <sld:Title>SO: Plan</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Schienenverkehrsrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Schienenverkehrsrecht</sld:Name>
        <sld:FeatureTypeName>SO_Schienenverkehrsrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_schienenverkehrsrecht</sld:Name>
          <sld:Title>SO: Schienenverkehrsrecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#A591B3</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1.0</sld:CssParameter>
            </sld:Fill>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_SchutzgebietNaturschutzrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_SchutzgebietNaturschutzrecht</sld:Name>
        <sld:FeatureTypeName>SO_SchutzgebietNaturschutzrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_schutzgebietnaturschutzrecht</sld:Name>
          <sld:Title>SO: SchutzgebietNaturschutzrecht Flaeche</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_SchutzgebietSonstigesRecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_SchutzgebietSonstigesRecht</sld:Name>
        <sld:FeatureTypeName>SO_SchutzgebietSonstigesRecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_schutzgebietsonstigesrecht</sld:Name>
          <sld:Title>SO: SchutzgebietSonstigesRecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_SchutzgebietWasserrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_SchutzgebietWasserrecht</sld:Name>
        <sld:FeatureTypeName>SO_SchutzgebietWasserrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_schutzgebietwasserrecht</sld:Name>
          <sld:Title>SO: SchutzgebietWasserrecht Flaeche</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Sichtflaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Sichtflaeche</sld:Name>
        <sld:FeatureTypeName>SO_Sichtflaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_sichtflaeche</sld:Name>
          <sld:Title>SO: Sichtflaeche</sld:Title>
          <sld:MaxScaleDenominator>1000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_SonstigesRecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_SonstigesRecht</sld:Name>
        <sld:FeatureTypeName>SO_SonstigesRecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_sonstigesrecht</sld:Name>
          <sld:Title>SO: SonstigesRecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Strassenverkehr</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Strassenverkehr</sld:Name>
        <sld:FeatureTypeName>SO_Strassenverkehr</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_strassenverkehr</sld:Name>
          <sld:Title>Straßenverkehrsfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Strassenverkehrsrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Strassenverkehrsrecht</sld:Name>
        <sld:FeatureTypeName>SO_Strassenverkehrsrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_strassenverkehrsrecht</sld:Name>
          <sld:Title>SO: Strassenverkehrsrecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#EAC530</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1.0</sld:CssParameter>
            </sld:Fill>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_TextAbschnittFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_TextAbschnittFlaeche</sld:Name>
        <sld:FeatureTypeName>SO_TextAbschnittFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_textabschnittflaeche</sld:Name>
          <sld:Title>SO: TextAbschnittFlaeche</sld:Title>
          <sld:MaxScaleDenominator>1000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Wasserrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Wasserrecht</sld:Name>
        <sld:FeatureTypeName>SO_Wasserrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_wasserrecht</sld:Name>
          <sld:Title>SO: Wasserrecht</sld:Title>
          <sld:MaxScaleDenominator>25000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#FD341F</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">2 2</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>SO_Wasserwirtschaft</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>SO_Wasserwirtschaft</sld:Name>
        <sld:FeatureTypeName>SO_Wasserwirtschaft</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_wasserwirtschaft</sld:Name>
          <sld:Title>SO: Wasserwirtschaft Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>XP_FPO</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>XP_FPO</sld:Name>
        <sld:FeatureTypeName>XP_FPO</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_xp_fpo</sld:Name>
          <sld:Title>SO Präsentationsobjekt</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#B1B1B1</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>XP_LPO</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>XP_LPO</sld:Name>
        <sld:FeatureTypeName>XP_LPO</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_xp_lpo</sld:Name>
          <sld:Title>SO: Linienhaftes Präsentationsobjekt</sld:Title>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#B1B1B1</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>XP_PPO</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>XP_PPO</sld:Name>
        <sld:FeatureTypeName>XP_PPO</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>so_xp_ppo</sld:Name>
          <sld:Title>schriftinhalt</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
          <sld:PointSymbolizer>
            <sld:Graphic>
              <sld:Mark>
                <sld:WellKnownName>circle</sld:WellKnownName>
                <sld:Fill>
                  <sld:CssParameter name="fill">#000000</sld:CssParameter>
                  <sld:CssParameter name="fill-opacity">0</sld:CssParameter>
                </sld:Fill>
              </sld:Mark>
              <sld:Size>6</sld:Size>
            </sld:Graphic>
          </sld:PointSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
</sld:StyledLayerDescriptor>
