<?xml version='1.0' encoding='utf-8'?>
<!-- Erzeugt von qml2sld.py aus den QML-Zeichenvorschriften des xplan-reader 0.37.0
     (GPL v3, kreis-viersen/xplan-reader) — nicht von Hand aendern. -->
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.0.0">
  <NamedLayer>
    <Name>RP_Wasserverkehr_Punkt</Name>
    <UserStyle>
      <Name>RP_Wasserverkehr_Punkt</Name>
      <Title>RP_Wasserverkehr_Punkt</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>Hafen</Name>
          <Title>Hafen</Title>
          <ogc:Filter>
            <ogc:PropertyIsLike wildCard="%" singleChar="_" escapeChar="\" matchCase="false">
              <ogc:PropertyName>typ</ogc:PropertyName>
              <ogc:Literal>100%</ogc:Literal>
            </ogc:PropertyIsLike>
          </ogc:Filter>
          <MinScaleDenominator>1</MinScaleDenominator>
          <MaxScaleDenominator>32001</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <ExternalGraphic>
                <OnlineResource xlink:type="simple" xlink:href="symbole/sym_c46967b80e.svg" />
                <Format>image/svg+xml</Format>
              </ExternalGraphic>
              <Size>60</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>weiteres</Name>
          <Title>weiteres</Title>
          <ElseFilter />
          <MinScaleDenominator>1</MinScaleDenominator>
          <MaxScaleDenominator>32001</MaxScaleDenominator>
          <PointSymbolizer>
            <Graphic>
              <ExternalGraphic>
                <OnlineResource xlink:type="simple" xlink:href="symbole/sym_c46967b80e.svg" />
                <Format>image/svg+xml</Format>
              </ExternalGraphic>
              <Size>30</Size>
            </Graphic>
          </PointSymbolizer>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>circle</WellKnownName>
                <Fill>
                  <CssParameter name="fill">#0000de</CssParameter>
                </Fill>
                <Stroke>
                  <CssParameter name="stroke">#232323</CssParameter>
                  <CssParameter name="stroke-width">0.5</CssParameter>
                </Stroke>
              </Mark>
              <Size>30</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
