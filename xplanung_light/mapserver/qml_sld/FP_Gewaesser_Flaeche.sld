<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.0.0">
  <NamedLayer>
    <Name>FP_Gewaesser_Flaeche</Name>
    <UserStyle>
      <Name>FP_Gewaesser_Flaeche</Name>
      <Title>FP_Gewaesser_Flaeche</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>alle</Name>
          <Title>alle</Title>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#75c7ff</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#75c7ff</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Fliessgewaesser</Name>
          <Title>Fliessgewaesser</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1200</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#75c7ff</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#75c7ff</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Wasserfläche</Name>
          <Title>Wasserfläche</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1100</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#75c7ff</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#75c7ff</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Hafen</Name>
          <Title>Hafen</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1000</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#75c7ff</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#232323</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <ExternalGraphic>
                    <OnlineResource xlink:type="simple" xlink:href="symbole/sym_dd38d0fa14.svg" />
                    <Format>image/svg+xml</Format>
                  </ExternalGraphic>
                  <ExternalGraphic>
                    <OnlineResource xlink:type="simple" xlink:href="symbole/sym_33b31cf7d8.svg" />
                    <Format>image/svg+xml</Format>
                  </ExternalGraphic>
                  <Size>5</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Sportboothafen</Name>
          <Title>Sportboothafen</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>10000</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#75c7ff</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#232323</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <ExternalGraphic>
                    <OnlineResource xlink:type="simple" xlink:href="symbole/sym_dd38d0fa14.svg" />
                    <Format>image/svg+xml</Format>
                  </ExternalGraphic>
                  <ExternalGraphic>
                    <OnlineResource xlink:type="simple" xlink:href="symbole/sym_33b31cf7d8.svg" />
                    <Format>image/svg+xml</Format>
                  </ExternalGraphic>
                  <Size>5</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Sonstiges</Name>
          <Title>Sonstiges</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>9999</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#75c7ff</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#232323</CssParameter>
              <CssParameter name="stroke-width">0.9827</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Zweckbestimmung nicht definiert</Name>
          <Title>Zweckbestimmung nicht definiert</Title>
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
