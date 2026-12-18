<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" version="1.0.0">
  <NamedLayer>
    <Name>RP_Wasserschutz_Flaeche</Name>
    <UserStyle>
      <Name>RP_Wasserschutz_Flaeche</Name>
      <Title>RP_Wasserschutz_Flaeche</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>Vorranggebiet</Name>
          <Title>Vorranggebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1000</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorrangstandort</Name>
          <Title>Vorrangstandort</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1001</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorbehaltsgebiet</Name>
          <Title>Vorbehaltsgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1100</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorbehaltsstandort</Name>
          <Title>Vorbehaltsstandort</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1101</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Eignungsgebiet</Name>
          <Title>Eignungsgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1200</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorrang und Eignungsgebiet</Name>
          <Title>Vorrang und Eignungsgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1300</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Ausschlussgebiet</Name>
          <Title>Ausschlussgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1400</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorsorgegebiet</Name>
          <Title>Vorsorgegebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1500</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorsorgestandort</Name>
          <Title>Vorsorgestandort</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1501</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Vorzugsraum</Name>
          <Title>Vorzugsraum</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1600</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Potenzialgebiet</Name>
          <Title>Potenzialgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1700</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Schwerpunktraum</Name>
          <Title>Schwerpunktraum</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>1800</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>sonst. Gebiet</Name>
          <Title>sonst. Gebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
              <ogc:Literal>9999</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>circle</WellKnownName>
                    <Fill>
                      <CssParameter name="fill">#187fe9</CssParameter>
                    </Fill>
                    <Stroke>
                      <CssParameter name="stroke">#187fe9</CssParameter>
                      <CssParameter name="stroke-width">0.7559</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>2.268</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#187fe9</CssParameter>
              <CssParameter name="stroke-width">1.361</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>gebietsTyp nicht definiert</Name>
          <Title>gebietsTyp nicht definiert</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>gebietsTyp</ogc:PropertyName>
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
