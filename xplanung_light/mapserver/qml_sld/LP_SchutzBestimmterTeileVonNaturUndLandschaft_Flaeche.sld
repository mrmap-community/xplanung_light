<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" version="1.0.0">
  <NamedLayer>
    <Name>LP_SchutzBestimmterTeileVonNaturUndLandschaft_Flaeche</Name>
    <UserStyle>
      <Name>LP_SchutzBestimmterTeileVonNaturUndLandschaft_Flaeche</Name>
      <Title>LP_SchutzBestimmterTeileVonNaturUndLandschaft_Flaeche</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>davon Naturschutzgebiet</Name>
          <Title>davon Naturschutzgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#267300</CssParameter>
                      <CssParameter name="stroke-width">1.323</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>3.969</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#267300</CssParameter>
              <CssParameter name="stroke-width">1.984</CssParameter>
              <CssParameter name="stroke-linejoin">mitre</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Nationalpark</Name>
          <Title>davon Nationalpark</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Biosphärenreservat</Name>
          <Title>davon Biosphärenreservat</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Landschaftsschutzgebiet</Name>
          <Title>davon Landschaftsschutzgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#38a800</CssParameter>
                      <CssParameter name="stroke-width">1.323</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>13.23</Size>
                  <Rotation>
                    <ogc:Literal>90</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#38a800</CssParameter>
              <CssParameter name="stroke-width">1.984</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
            <PerpendicularOffset>0.9921</PerpendicularOffset>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Naturpark</Name>
          <Title>davon Naturpark</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Naturdenkmal</Name>
          <Title>davon Naturdenkmal</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Geschützter Landschaftsbestandteil</Name>
          <Title>davon Geschützter Landschaftsbestandteil</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
              <ogc:Literal>1600</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Gesetzlich geschütztes Biotop</Name>
          <Title>davon Gesetzlich geschütztes Biotop</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
              <ogc:Literal>1700</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Natura 2000</Name>
          <Title>davon Natura 2000</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
              <ogc:Literal>1800</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Gebiet gemeinschaftlicher Bedeutung</Name>
          <Title>davon Gebiet gemeinschaftlicher Bedeutung</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
              <ogc:Literal>18000</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Europäisches Vogelschutzgebiet</Name>
          <Title>davon Europäisches Vogelschutzgebiet</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
              <ogc:Literal>18001</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Nationales Naturmonument</Name>
          <Title>davon Nationales Naturmonument</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
              <ogc:Literal>2000</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <GraphicFill>
                <Graphic>
                  <Mark>
                    <WellKnownName>horline</WellKnownName>
                    <Stroke>
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon sonstige Schutzgebietskategorie</Name>
          <Title>davon sonstige Schutzgebietskategorie</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
                      <CssParameter name="stroke">#00aa00</CssParameter>
                      <CssParameter name="stroke-width">1.134</CssParameter>
                    </Stroke>
                  </Mark>
                  <Size>11.34</Size>
                  <Rotation>
                    <ogc:Literal>45</ogc:Literal>
                  </Rotation>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
          <LineSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#00aa00</CssParameter>
              <CssParameter name="stroke-width">1.739</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
              <CssParameter name="stroke-linecap">square</CssParameter>
            </Stroke>
          </LineSymbolizer>
        </Rule>
        <Rule>
          <Name>davon nicht festgelegt</Name>
          <Title>davon nicht festgelegt</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>artDerFestlegung</ogc:PropertyName>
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
