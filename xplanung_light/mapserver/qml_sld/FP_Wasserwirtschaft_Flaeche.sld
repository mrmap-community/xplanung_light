<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" version="1.0.0">
  <NamedLayer>
    <Name>FP_Wasserwirtschaft_Flaeche</Name>
    <UserStyle>
      <Name>FP_Wasserwirtschaft_Flaeche</Name>
      <Title>FP_Wasserwirtschaft_Flaeche</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>alles</Name>
          <Title>alles</Title>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2373eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.7</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>7.559</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2373eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.7</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>7.559</Size>
                  <Rotation>
                    <ogc:Literal>135</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#2373eb</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>davon ohne Zweckbestimmung</Name>
          <Title>davon ohne Zweckbestimmung</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal />
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#ff0000</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#ff0000</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
