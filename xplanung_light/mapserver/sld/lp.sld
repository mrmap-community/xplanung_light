<?xml version="1.0" encoding="UTF-8"?>
<!-- Aus SE (XPlanBox, deegree) erzeugt mit se_nach_sld.py — Naeherung,
     siehe Kopfzeile des Werkzeugs. Lizenz der Vorlagen: AGPL v3 (lat/lon). -->
<sld:StyledLayerDescriptor version="1.1.0"
    xmlns:sld="http://www.opengis.net/sld"
    xmlns:ogc="http://www.opengis.net/ogc"
    xmlns:xlink="http://www.w3.org/1999/xlink">
  <sld:NamedLayer>
    <sld:Name>LP_Abgrenzung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Abgrenzung</sld:Name>
        <sld:FeatureTypeName>LP_Abgrenzung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_abgrenzung</sld:Name>
          <sld:Title>LP: Abgrenzung</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_AllgGruenflaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_AllgGruenflaeche</sld:Name>
        <sld:FeatureTypeName>LP_AllgGruenflaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_allggruenfl</sld:Name>
          <sld:Title>LP: allgemeine Grünfläche</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#70944D</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1</sld:CssParameter>
            </sld:Fill>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_AnpflanzungBindungErhaltung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_AnpflanzungBindungErhaltung</sld:Name>
        <sld:FeatureTypeName>LP_AnpflanzungBindungErhaltung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_anpflanzbinderh</sld:Name>
          <sld:Title>BP: Erhalt und Bindung</sld:Title>
          <sld:MaxScaleDenominator>2500</sld:MaxScaleDenominator>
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
    <sld:Name>LP_Ausgleich</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Ausgleich</sld:Name>
        <sld:FeatureTypeName>LP_Ausgleich</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_ausgleich</sld:Name>
          <sld:Title>Flächen zur Pflege</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_Bereich</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Bereich</sld:Name>
        <sld:FeatureTypeName>LP_Bereich</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_ber</sld:Name>
          <sld:Title>LP: Bereich</sld:Title>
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
    <sld:Name>LP_BiotopverbundBiotopvernetzung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_BiotopverbundBiotopvernetzung</sld:Name>
        <sld:FeatureTypeName>LP_BiotopverbundBiotopvernetzung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_biotopverbundbiotopvernetzung</sld:Name>
          <sld:Title>LP: BiotopverbundBiotopvernetzung Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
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
    <sld:Name>LP_Biotopverbundflaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Biotopverbundflaeche</sld:Name>
        <sld:FeatureTypeName>LP_Biotopverbundflaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_biotopverbundfl</sld:Name>
          <sld:Title>LP: Biotopverbund</sld:Title>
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
    <sld:Name>LP_Bodenschutzrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Bodenschutzrecht</sld:Name>
        <sld:FeatureTypeName>LP_Bodenschutzrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_bodenschutzrecht</sld:Name>
          <sld:Title>LP: Bodenschutzrecht</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_Denkmalschutzrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Denkmalschutzrecht</sld:Name>
        <sld:FeatureTypeName>LP_Denkmalschutzrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_denkmschrecht</sld:Name>
          <sld:Title>LP: Denkmalschutzrecht</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">7.5</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">1.25 17.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_Eingriffsregelung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Eingriffsregelung</sld:Name>
        <sld:FeatureTypeName>LP_Eingriffsregelung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_eingriffsregelung</sld:Name>
          <sld:Title>LP: Eingriffsregelung Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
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
    <sld:Name>LP_ErholungFreizeit</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_ErholungFreizeit</sld:Name>
        <sld:FeatureTypeName>LP_ErholungFreizeit</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_erholungfreizeit</sld:Name>
          <sld:Title>LP: Erholung und Freizeit</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_Forstrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Forstrecht</sld:Name>
        <sld:FeatureTypeName>LP_Forstrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_forstrecht</sld:Name>
          <sld:Title>LP: Forstrecht</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_GenerischesObjekt</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_GenerischesObjekt</sld:Name>
        <sld:FeatureTypeName>LP_GenerischesObjekt</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_genobj</sld:Name>
          <sld:Title>LP: Generisches Objekt</sld:Title>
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
    <sld:Name>LP_Landschaftsbild</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Landschaftsbild</sld:Name>
        <sld:FeatureTypeName>LP_Landschaftsbild</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_landschaftsbild</sld:Name>
          <sld:Title>LP: Landschaftsbild</sld:Title>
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
    <sld:Name>LP_NutzungsAusschluss</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NutzungsAusschluss</sld:Name>
        <sld:FeatureTypeName>LP_NutzungsAusschluss</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_nutzausschl</sld:Name>
          <sld:Title>LP: Nutzungsausschluß</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NutzungserfordernisRegelung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NutzungserfordernisRegelung</sld:Name>
        <sld:FeatureTypeName>LP_NutzungserfordernisRegelung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_nutzerforderregelung</sld:Name>
          <sld:Title>Flächen zum Schutz und zur Pflege</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_Plan</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Plan</sld:Name>
        <sld:FeatureTypeName>LP_Plan</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_plan</sld:Name>
          <sld:Title>RP: Plan</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">140 40</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_PlanerischeVertiefung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_PlanerischeVertiefung</sld:Name>
        <sld:FeatureTypeName>LP_PlanerischeVertiefung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_planerischevertief</sld:Name>
          <sld:Title>LP: Planerische Vertiefung</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_RasterplanAenderung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_RasterplanAenderung</sld:Name>
        <sld:FeatureTypeName>LP_RasterplanAenderung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_rasterplanaender</sld:Name>
          <sld:Title>LP: RasterplanAenderung</sld:Title>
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
    <sld:Name>LP_RasterplanAenderung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_RasterplanAenderung</sld:Name>
        <sld:FeatureTypeName>LP_RasterplanAenderung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_rasterplanaenderung</sld:Name>
          <sld:Title>LP: Rasterplanänderung</sld:Title>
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
    <sld:Name>LP_SchutzBestimmterTeileVonNaturUndLandschaft</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_SchutzBestimmterTeileVonNaturUndLandschaft</sld:Name>
        <sld:FeatureTypeName>LP_SchutzBestimmterTeileVonNaturUndLandschaft</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_schutzbestimmterteilevonnaturundlandschaft</sld:Name>
          <sld:Title>LP: SchutzBestimmterTeileVonNaturUndLandschaft Flaeche</sld:Title>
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
    <sld:Name>LP_SchutzobjektBundesrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_SchutzobjektBundesrecht</sld:Name>
        <sld:FeatureTypeName>LP_SchutzobjektBundesrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_schutzobjbundesrecht</sld:Name>
          <sld:Title>LP: Schutzobjekt Bundesrecht</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_SchutzobjektInternatRecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_SchutzobjektInternatRecht</sld:Name>
        <sld:FeatureTypeName>LP_SchutzobjektInternatRecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_schutzobjinterrecht</sld:Name>
          <sld:Title>LP: Schutzobjekt Internationales Recht</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">7.5</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">0.5 2.5 0.5 2.5 0.5 2.5 0.5 2.5 0.5 20</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_SchutzPflegeEntwicklung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_SchutzPflegeEntwicklung</sld:Name>
        <sld:FeatureTypeName>LP_SchutzPflegeEntwicklung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_schutzpflentw</sld:Name>
          <sld:Title>Flächen zur Pflege</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_SonstigesRecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_SonstigesRecht</sld:Name>
        <sld:FeatureTypeName>LP_SonstigesRecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_sonstsrecht</sld:Name>
          <sld:Title>LP: Sonstiges Recht</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">7.5</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">1.25 17.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_TextAbschnitt</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_TextAbschnitt</sld:Name>
        <sld:FeatureTypeName>LP_TextAbschnitt</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_textabschn</sld:Name>
          <sld:Title>LP: TextAbschnitt</sld:Title>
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
    <sld:Name>LP_TextAbschnittObjekt</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_TextAbschnittObjekt</sld:Name>
        <sld:FeatureTypeName>LP_TextAbschnittObjekt</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_textabschnittobjekt</sld:Name>
          <sld:Title>LP: TextAbschnittObjekt Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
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
    <sld:Name>LP_WasserrechtGemeingebrEinschraenkungNaturschutz</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_WasserrechtGemeingebrEinschraenkungNaturschutz</sld:Name>
        <sld:FeatureTypeName>LP_WasserrechtGemeingebrEinschraenkungNaturschutz</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_wrgemgebreinschrnats</sld:Name>
          <sld:Title>Wasserrechtliche Einschränkungen</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_WasserrechtSchutzgebiet</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_WasserrechtSchutzgebiet</sld:Name>
        <sld:FeatureTypeName>LP_WasserrechtSchutzgebiet</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_wrschutzgeb</sld:Name>
          <sld:Title>LP: Wasserrechtliche Schutzgebiete</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_WasserrechtSonstige</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_WasserrechtSonstige</sld:Name>
        <sld:FeatureTypeName>LP_WasserrechtSonstige</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_wrsonst</sld:Name>
          <sld:Title>LP: Sonstiges Wasserrecht</sld:Title>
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
    <sld:Name>LP_WasserrechtWirtschaftAbflussHochwSchutz</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_WasserrechtWirtschaftAbflussHochwSchutz</sld:Name>
        <sld:FeatureTypeName>LP_WasserrechtWirtschaftAbflussHochwSchutz</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_wrwirtschabflusshws</sld:Name>
          <sld:Title>LP: Wasserrechtliche Gebiete</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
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
          <sld:Name>lp_xp_fpo</sld:Name>
          <sld:Title>LP: Flächenhaftes Präsentationsobjekt</sld:Title>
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
          <sld:Name>lp_xp_lpo</sld:Name>
          <sld:Title>LP: Linienhaftes Präsentationsobjekt</sld:Title>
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
          <sld:Name>lp_xp_ppo</sld:Name>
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
  <sld:NamedLayer>
    <sld:Name>LP_ZieleErfordernisseMassnahmen</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_ZieleErfordernisseMassnahmen</sld:Name>
        <sld:FeatureTypeName>LP_ZieleErfordernisseMassnahmen</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_zieleerfordernissemassnahmen</sld:Name>
          <sld:Title>LP: ZieleErfordernisseMassnahmen Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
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
    <sld:Name>LP_ZuBegruenendeGrundstueckflaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_ZuBegruenendeGrundstueckflaeche</sld:Name>
        <sld:FeatureTypeName>LP_ZuBegruenendeGrundstueckflaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_zubegruenendegrundstueckflaeche</sld:Name>
          <sld:Title>LP: ZuBegruenendeGrundstueckflaeche</sld:Title>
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
    <sld:Name>LP_Zwischennutzung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_Zwischennutzung</sld:Name>
        <sld:FeatureTypeName>LP_Zwischennutzung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lp_zwischennutz</sld:Name>
          <sld:Title>LP: Zwischennutzung</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_Biotopschutz</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_Biotopschutz</sld:Name>
        <sld:FeatureTypeName>LP_NRW_Biotopschutz</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_biotopschutz</sld:Name>
          <sld:Title>LP: NRW Biotopschutz</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_Brachflaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_Brachflaeche</sld:Name>
        <sld:FeatureTypeName>LP_NRW_Brachflaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_brachfl</sld:Name>
          <sld:Title>LP: NRW Brachfläche</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_ElementeKulturlandschaft</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_ElementeKulturlandschaft</sld:Name>
        <sld:FeatureTypeName>LP_NRW_ElementeKulturlandschaft</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_elkulturlandsch</sld:Name>
          <sld:Title>LP: NRW Elemente der Kulturlandschaft</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_ForstlicheFestsetzung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_ForstlicheFestsetzung</sld:Name>
        <sld:FeatureTypeName>LP_NRW_ForstlicheFestsetzung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_forstlichefests</sld:Name>
          <sld:Title>LP: NRW Forstliche Festsetzungen</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_PflegeAnpflanzung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_PflegeAnpflanzung</sld:Name>
        <sld:FeatureTypeName>LP_NRW_PflegeAnpflanzung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_pflegeanpflanz</sld:Name>
          <sld:Title>LP: NRW Pflege und Anpflanzung</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_PflegeLandschaftsbild</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_PflegeLandschaftsbild</sld:Name>
        <sld:FeatureTypeName>LP_NRW_PflegeLandschaftsbild</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_pflegelandschbild</sld:Name>
          <sld:Title>LP: NRW Pflege des Landschaftsbildes</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_SchutzobjektLandesrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_SchutzobjektLandesrecht</sld:Name>
        <sld:FeatureTypeName>LP_NRW_SchutzobjektLandesrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_schutzobjlandrecht</sld:Name>
          <sld:Title>LP: NRW Schutzobjekt</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_SonstigeMassnahme</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_SonstigeMassnahme</sld:Name>
        <sld:FeatureTypeName>LP_NRW_SonstigeMassnahme</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_sonstmassn</sld:Name>
          <sld:Title>LP: NRW Sonstige Maßnahme</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_StrukturenElementeBesiedelterBereich</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_StrukturenElementeBesiedelterBereich</sld:Name>
        <sld:FeatureTypeName>LP_NRW_StrukturenElementeBesiedelterBereich</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_struktelbesiedber</sld:Name>
          <sld:Title>LP: NRW Strukturen Besiedelter Bereich</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_TemporaererLandschaftsschutz</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_TemporaererLandschaftsschutz</sld:Name>
        <sld:FeatureTypeName>LP_NRW_TemporaererLandschaftsschutz</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_templandschschutz</sld:Name>
          <sld:Title>LP: NRW Temporärer Landschaftsschutz</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>LP_NRW_VerpflichtungWRRL</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>LP_NRW_VerpflichtungWRRL</sld:Name>
        <sld:FeatureTypeName>LP_NRW_VerpflichtungWRRL</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>lpnw_verpflichtungwrrl</sld:Name>
          <sld:Title>LP: NRW Verpflichtung nach WRRL</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
</sld:StyledLayerDescriptor>
