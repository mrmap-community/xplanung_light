<?xml version="1.0" encoding="UTF-8"?>
<!-- Aus SE (XPlanBox, deegree) erzeugt mit se_nach_sld.py — Naeherung,
     siehe Kopfzeile des Werkzeugs. Lizenz der Vorlagen: AGPL v3 (lat/lon). -->
<sld:StyledLayerDescriptor version="1.1.0"
    xmlns:sld="http://www.opengis.net/sld"
    xmlns:ogc="http://www.opengis.net/ogc"
    xmlns:xlink="http://www.w3.org/1999/xlink">
  <sld:NamedLayer>
    <sld:Name>FP_Abgrabung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Abgrabung</sld:Name>
        <sld:FeatureTypeName>FP_Abgrabung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_abgrabung</sld:Name>
          <sld:Title>FP: Abgrabung Flaeche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">3.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_AbgrabungsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_AbgrabungsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_AbgrabungsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_abgrabungsfl</sld:Name>
          <sld:Title>FP: Abgrabungsfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">3.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_AnpassungKlimawandel</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_AnpassungKlimawandel</sld:Name>
        <sld:FeatureTypeName>FP_AnpassungKlimawandel</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_anpassklimaw</sld:Name>
          <sld:Title>FP: AnpassungKlimawandel</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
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
    <sld:Name>FP_AufschuettungsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_AufschuettungsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_AufschuettungsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_aufschuettsfl</sld:Name>
          <sld:Title>FP: Aufschüttungsfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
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
    <sld:Name>FP_Aufschuettung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Aufschuettung</sld:Name>
        <sld:FeatureTypeName>FP_Aufschuettung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_aufschuettung</sld:Name>
          <sld:Title>FP: Aufschuettung</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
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
    <sld:Name>FP_AusgleichsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_AusgleichsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_AusgleichsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_ausgleichsfl</sld:Name>
          <sld:Title>FP: Ausgleichsfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#808080</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">3.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_BebauungsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_BebauungsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_BebauungsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_bebausfl</sld:Name>
          <sld:Title>FP: Wohnbaufläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#CF9377</sld:CssParameter>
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
    <sld:Name>FP_Bereich</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Bereich</sld:Name>
        <sld:FeatureTypeName>FP_Bereich</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_ber</sld:Name>
          <sld:Title>FP: Bereich</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">3.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_Bodenschaetze</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Bodenschaetze</sld:Name>
        <sld:FeatureTypeName>FP_Bodenschaetze</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_bs</sld:Name>
          <sld:Title>FP: Bodenschätze</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#FFFFFF</sld:CssParameter>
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
    <sld:Name>FP_DarstellungNachLandesrecht</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_DarstellungNachLandesrecht</sld:Name>
        <sld:FeatureTypeName>FP_DarstellungNachLandesrecht</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_darstellungnachlandesrecht</sld:Name>
          <sld:Title>FP: DarstellungNachLandesrecht</sld:Title>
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
    <sld:Name>FP_FlaecheOhneDarstellung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_FlaecheOhneDarstellung</sld:Name>
        <sld:FeatureTypeName>FP_FlaecheOhneDarstellung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_flaecheohnedarstellung</sld:Name>
          <sld:Title>FP: FlaecheOhneDarstellung</sld:Title>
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
    <sld:Name>FP_Gemeinbedarf</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Gemeinbedarf</sld:Name>
        <sld:FeatureTypeName>FP_Gemeinbedarf</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_gembedarf</sld:Name>
          <sld:Title>FP: Gemeinbedarf</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#E94EA5</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">5.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_Gewaesser</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Gewaesser</sld:Name>
        <sld:FeatureTypeName>FP_Gewaesser</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_gew</sld:Name>
          <sld:Title>FP: Gewässer Fläche</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#75c7ff</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">1</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_Gruen</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Gruen</sld:Name>
        <sld:FeatureTypeName>FP_Gruen</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_gruen</sld:Name>
          <sld:Title>FP: Grünfläche Privat</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#80E41B</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_KeineZentrAbwasserBeseitigungFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_KeineZentrAbwasserBeseitigungFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_KeineZentrAbwasserBeseitigungFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_keinezentrabwbesfl</sld:Name>
          <sld:Title>FP: ohne zentrale Abwasserbeseitigung</sld:Title>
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
    <sld:Name>FP_Kennzeichnung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Kennzeichnung</sld:Name>
        <sld:FeatureTypeName>FP_Kennzeichnung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_kennz</sld:Name>
          <sld:Title>FP: Naturgewalten</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#808080</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">2.5</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_Landwirtschaft</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Landwirtschaft</sld:Name>
        <sld:FeatureTypeName>FP_Landwirtschaft</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_lw</sld:Name>
          <sld:Title>FP: Landwirtschaft</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#CCE968</sld:CssParameter>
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
    <sld:Name>FP_LandwirtschaftsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_LandwirtschaftsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_LandwirtschaftsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_lwfl</sld:Name>
          <sld:Title>FP: Landwirtschaftsfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#CCE968</sld:CssParameter>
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
    <sld:Name>FP_NatuerlicherKlimaschutz</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_NatuerlicherKlimaschutz</sld:Name>
        <sld:FeatureTypeName>FP_NatuerlicherKlimaschutz</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_natKlimaschutz</sld:Name>
          <sld:Title>FP: Natürlicher Klimaschutz</sld:Title>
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
    <sld:Name>FP_NutzungsbeschraenkungsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_NutzungsbeschraenkungsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_NutzungsbeschraenkungsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_nutzbeschraenkfl</sld:Name>
          <sld:Title>FP: Nutzungsbeschränkung</sld:Title>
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
    <sld:Name>FP_Nutzungsbeschraenkung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Nutzungsbeschraenkung</sld:Name>
        <sld:FeatureTypeName>FP_Nutzungsbeschraenkung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_nutzungsbeschraenkung</sld:Name>
          <sld:Title>FP: Nutzungsbeschraenkung Flaeche</sld:Title>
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
    <sld:Name>FP_Plan</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Plan</sld:Name>
        <sld:FeatureTypeName>FP_Plan</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_plan</sld:Name>
          <sld:Title>FP: Plan</sld:Title>
          <sld:PolygonSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">2.0</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_PrivilegiertesVorhaben</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_PrivilegiertesVorhaben</sld:Name>
        <sld:FeatureTypeName>FP_PrivilegiertesVorhaben</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_privvorh</sld:Name>
          <sld:Title>FP: Privilegiertes Vorhaben</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#ff0070</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">10.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">1</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_RasterplanAenderung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_RasterplanAenderung</sld:Name>
        <sld:FeatureTypeName>FP_RasterplanAenderung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_rasterplanaender</sld:Name>
          <sld:Title>FP: Rasterplanänderung</sld:Title>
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
    <sld:Name>FP_SchutzPflegeEntwicklung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_SchutzPflegeEntwicklung</sld:Name>
        <sld:FeatureTypeName>FP_SchutzPflegeEntwicklung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_schutzpflentw</sld:Name>
          <sld:Title>FP: Schutz-, Pflege- und Entwicklungsfläche</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.5</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_SpielSportanlage</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_SpielSportanlage</sld:Name>
        <sld:FeatureTypeName>FP_SpielSportanlage</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_spispoanl</sld:Name>
          <sld:Title>FP: Spiel- und Sportanlagen</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">7.5</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_Strassenverkehr</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Strassenverkehr</sld:Name>
        <sld:FeatureTypeName>FP_Strassenverkehr</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_strverk</sld:Name>
          <sld:Title>FP: Strassenverkehr</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#fddf1b</sld:CssParameter>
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
    <sld:Name>FP_TextAbschnitt</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_TextAbschnitt</sld:Name>
        <sld:FeatureTypeName>FP_TextAbschnitt</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_textabschn</sld:Name>
          <sld:Title>FP: TextAbschnitt</sld:Title>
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
    <sld:Name>FP_TextAbschnittFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_TextAbschnittFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_TextAbschnittFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_textabschnittflaeche</sld:Name>
          <sld:Title>FP: TextAbschnittFlaeche</sld:Title>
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
    <sld:Name>FP_TextlicheDarstellungsFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_TextlicheDarstellungsFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_TextlicheDarstellungsFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_textldarstfl</sld:Name>
          <sld:Title>FP: Bereich textlicher Festsetzungen</sld:Title>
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
    <sld:Name>FP_UnverbindlicheVormerkung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_UnverbindlicheVormerkung</sld:Name>
        <sld:FeatureTypeName>FP_UnverbindlicheVormerkung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_unverbindlvormerk</sld:Name>
          <sld:Title>FP: Unverbindliche Vormerkung</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">5 2</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_VerEntsorgung</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_VerEntsorgung</sld:Name>
        <sld:FeatureTypeName>FP_VerEntsorgung</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_verentsorgung</sld:Name>
          <sld:Title>FP: Ver– und Entsorgung</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
            </sld:Stroke>
          </sld:LineSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_VorbehalteFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_VorbehalteFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_VorbehalteFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_vorbehaltefl</sld:Name>
          <sld:Title>FP: Vorbehaltfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#ff0070</sld:CssParameter>
              <sld:CssParameter name="fill-opacity">1.0</sld:CssParameter>
            </sld:Fill>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#000000</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-dasharray">1</sld:CssParameter>
            </sld:Stroke>
          </sld:PolygonSymbolizer>
        </sld:Rule>
      </sld:FeatureTypeStyle>
    </sld:UserStyle>
  </sld:NamedLayer>
  <sld:NamedLayer>
    <sld:Name>FP_WaldFlaeche</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_WaldFlaeche</sld:Name>
        <sld:FeatureTypeName>FP_WaldFlaeche</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_waldfl</sld:Name>
          <sld:Title>FP: Waldfläche</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:PolygonSymbolizer>
            <sld:Fill>
              <sld:CssParameter name="fill">#34AB8F</sld:CssParameter>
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
    <sld:Name>FP_Wasserwirtschaft</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_Wasserwirtschaft</sld:Name>
        <sld:FeatureTypeName>FP_Wasserwirtschaft</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_wws</sld:Name>
          <sld:Title>FP: Wasserwirtschaft</sld:Title>
          <sld:MaxScaleDenominator>50000</sld:MaxScaleDenominator>
          <sld:LineSymbolizer>
            <sld:Stroke>
              <sld:CssParameter name="stroke">#232323</sld:CssParameter>
              <sld:CssParameter name="stroke-opacity">1.0</sld:CssParameter>
              <sld:CssParameter name="stroke-width">2.0</sld:CssParameter>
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
          <sld:Name>fp_xp_fpo</sld:Name>
          <sld:Title>FP: Flächenhaftes Präsentationsobjekt</sld:Title>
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
          <sld:Name>fp_xp_lpo</sld:Name>
          <sld:Title>FP: Linienhaftes Präsentationsobjekt</sld:Title>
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
          <sld:Name>fp_xp_ppo</sld:Name>
          <sld:Title>schriftinhalt</sld:Title>
          <sld:MaxScaleDenominator>10000</sld:MaxScaleDenominator>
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
    <sld:Name>FP_ZentralerVersorgungsbereich</sld:Name>
    <sld:UserStyle>
      <sld:FeatureTypeStyle>
        <sld:Name>FP_ZentralerVersorgungsbereich</sld:Name>
        <sld:FeatureTypeName>FP_ZentralerVersorgungsbereich</sld:FeatureTypeName>
        <sld:Rule>
          <sld:Name>fp_zentrversber</sld:Name>
          <sld:Title>FP: Zentraler Versorgungsbereich</sld:Title>
          <sld:MaxScaleDenominator>100000</sld:MaxScaleDenominator>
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
</sld:StyledLayerDescriptor>
