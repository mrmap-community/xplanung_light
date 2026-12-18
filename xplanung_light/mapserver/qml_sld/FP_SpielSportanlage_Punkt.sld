<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.0.0">
  <NamedLayer>
    <Name>FP_SpielSportanlage_Punkt</Name>
    <UserStyle>
      <Name>FP_SpielSportanlage_Punkt</Name>
      <Title>FP_SpielSportanlage_Punkt</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>restliche</Name>
          <Title>restliche</Title>
          <MinScaleDenominator>1000</MinScaleDenominator>
          <MaxScaleDenominator>2000</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <ExternalGraphic>
                <OnlineResource xlink:type="simple" xlink:href="symbole/sym_43e099263d.svg" />
                <Format>image/svg+xml</Format>
              </ExternalGraphic>
              <Size>66.81</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>restliche</Name>
          <Title>restliche</Title>
          <MinScaleDenominator>2000</MinScaleDenominator>
          <MaxScaleDenominator>4000</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <ExternalGraphic>
                <OnlineResource xlink:type="simple" xlink:href="symbole/sym_43e099263d.svg" />
                <Format>image/svg+xml</Format>
              </ExternalGraphic>
              <Size>33.41</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>restliche</Name>
          <Title>restliche</Title>
          <MinScaleDenominator>4000</MinScaleDenominator>
          <MaxScaleDenominator>7501</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <ExternalGraphic>
                <OnlineResource xlink:type="simple" xlink:href="symbole/sym_43e099263d.svg" />
                <Format>image/svg+xml</Format>
              </ExternalGraphic>
              <Size>17.25</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>zweckbestimmung nicht definiert</Name>
          <Title>zweckbestimmung nicht definiert</Title>
          <ogc:Filter>
            <ogc:And>
              <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
                <ogc:Literal />
              </ogc:PropertyIsEqualTo>
              <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>allgemein</ogc:PropertyName>
                <ogc:Literal />
              </ogc:PropertyIsEqualTo>
            </ogc:And>
          </ogc:Filter>
          <MinScaleDenominator>1000</MinScaleDenominator>
          <MaxScaleDenominator>2000</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>circle</WellKnownName>
                <Fill>
                  <CssParameter name="fill">#ff0000</CssParameter>
                </Fill>
                <Stroke>
                  <CssParameter name="stroke">#232323</CssParameter>
                  <CssParameter name="stroke-width">0.5</CssParameter>
                </Stroke>
              </Mark>
              <Size>66.81</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>zweckbestimmung nicht definiert</Name>
          <Title>zweckbestimmung nicht definiert</Title>
          <ogc:Filter>
            <ogc:And>
              <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
                <ogc:Literal />
              </ogc:PropertyIsEqualTo>
              <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>allgemein</ogc:PropertyName>
                <ogc:Literal />
              </ogc:PropertyIsEqualTo>
            </ogc:And>
          </ogc:Filter>
          <MinScaleDenominator>2000</MinScaleDenominator>
          <MaxScaleDenominator>4000</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>circle</WellKnownName>
                <Fill>
                  <CssParameter name="fill">#ff0000</CssParameter>
                </Fill>
                <Stroke>
                  <CssParameter name="stroke">#232323</CssParameter>
                  <CssParameter name="stroke-width">0.5</CssParameter>
                </Stroke>
              </Mark>
              <Size>33.41</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>zweckbestimmung nicht definiert</Name>
          <Title>zweckbestimmung nicht definiert</Title>
          <ogc:Filter>
            <ogc:And>
              <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
                <ogc:Literal />
              </ogc:PropertyIsEqualTo>
              <ogc:PropertyIsEqualTo>
                <ogc:PropertyName>allgemein</ogc:PropertyName>
                <ogc:Literal />
              </ogc:PropertyIsEqualTo>
            </ogc:And>
          </ogc:Filter>
          <MinScaleDenominator>4000</MinScaleDenominator>
          <MaxScaleDenominator>7501</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>circle</WellKnownName>
                <Fill>
                  <CssParameter name="fill">#ff0000</CssParameter>
                </Fill>
                <Stroke>
                  <CssParameter name="stroke">#232323</CssParameter>
                  <CssParameter name="stroke-width">0.5</CssParameter>
                </Stroke>
              </Mark>
              <Size>17.25</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
