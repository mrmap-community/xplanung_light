<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" version="1.0.0">
  <NamedLayer>
    <Name>BP_WasserwirtschaftsFlaeche_Flaeche</Name>
    <UserStyle>
      <Name>BP_WasserwirtschaftsFlaeche_Flaeche</Name>
      <Title>BP_WasserwirtschaftsFlaeche_Flaeche</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>alle</Name>
          <Title>alle</Title>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Hochwasser-Rückhaltebecken</Name>
          <Title>davon Hochwasser-Rückhaltebecken</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1000</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Überschwemmungsgefährdetes Gebiet</Name>
          <Title>davon Überschwemmungsgefährdetes Gebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1100</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Versickerungsfläche</Name>
          <Title>davon Versickerungsfläche</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1200</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Entwässerungsgraben</Name>
          <Title>davon Entwässerungsgraben</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1300</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Deich</Name>
          <Title>davon Deich</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1400</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Regen-Rückhaltebecken</Name>
          <Title>davon Regen-Rückhaltebecken</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>1500</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon sonst.Wasserwirtschaftsfläche</Name>
          <Title>davon sonst.Wasserwirtschaftsfläche</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>zweckbestimmung</ogc:PropertyName>
              <ogc:Literal>9999</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
                      <CssParameter name="stroke">#2381eb</CssParameter>
                      <CssParameter name="stroke-opacity">0.6</CssParameter>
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
          <Name>davon Zweckbestimmung nicht definiert</Name>
          <Title>davon Zweckbestimmung nicht definiert</Title>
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
