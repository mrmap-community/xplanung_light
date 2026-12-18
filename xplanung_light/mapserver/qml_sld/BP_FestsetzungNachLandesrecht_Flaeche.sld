<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.0.0">
  <NamedLayer>
    <Name>BP_FestsetzungNachLandesrecht_Flaeche</Name>
    <UserStyle>
      <Name>BP_FestsetzungNachLandesrecht_Flaeche</Name>
      <Title>BP_FestsetzungNachLandesrecht_Flaeche</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>alle</Name>
          <Title>alle</Title>
          <PolygonSymbolizer>
            <Stroke>
              <CssParameter name="stroke">#848484</CssParameter>
              <CssParameter name="stroke-width">3.628</CssParameter>
              <CssParameter name="stroke-linejoin">bevel</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>davon Vorgärten</Name>
          <Title>davon Vorgärten</Title>
          <ogc:Filter>
            <ogc:Or>
              <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\" matchCase="false">
                <ogc:PropertyName>kurzbeschreibung</ogc:PropertyName>
                <ogc:Literal>vorgarten</ogc:Literal>
              </ogc:PropertyIsLike>
              <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\" matchCase="false">
                <ogc:PropertyName>kurzbeschreibung</ogc:PropertyName>
                <ogc:Literal>vorgärten</ogc:Literal>
              </ogc:PropertyIsLike>
              <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\" matchCase="false">
                <ogc:PropertyName>text</ogc:PropertyName>
                <ogc:Literal>vorgarten</ogc:Literal>
              </ogc:PropertyIsLike>
              <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\" matchCase="false">
                <ogc:PropertyName>text</ogc:PropertyName>
                <ogc:Literal>vorgärten</ogc:Literal>
              </ogc:PropertyIsLike>
            </ogc:Or>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#00aa00</CssParameter>
              <CssParameter name="fill-opacity">0.18</CssParameter>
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
                    <OnlineResource xlink:type="simple" xlink:href="symbole/sym_10b98a7204.svg" />
                    <Format>image/svg+xml</Format>
                  </ExternalGraphic>
                  <Size>40</Size>
                </Graphic>
              </GraphicFill>
            </Fill>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
