import React from "react";
import { useForecastResource, useForecastSelection } from "../forecastContext";
import IndiaMap from "../components/IndiaMap";
import { Cycle, LeadSelect, Panel, Resource, Risk, Title, number, percentage, utc } from "../components/ForecastUI";

export default function RiskMap({ navigate }) {
  const { city, lead, setCity, setLead } = useForecastSelection();
  const map = useForecastResource(`map/${lead}`, (client, signal) => client.map(lead, signal));
  return <>
    <Title title="Regional risk map" description="City-level forecast risk for supported locations across India."><LeadSelect lead={lead} onChange={setLead} /></Title>
    <Resource state={map} label="Regional risk map">{({ features }) => {
      if (!features.length) return <div className="state">No supported cities are available for this selection.</div>;
      const selected = features.find(({ properties }) => properties.city === city)?.properties;
      return <>
        <Cycle record={features[0].properties} />
        <div className="map-grid regional-atlas">
          <Panel title="India city coverage" subtitle="Select a marker or a city to inspect its forecast.">
            <IndiaMap markers={features} city={city} onSelect={setCity}>
              {selected && <div className="map-popup" role="status" aria-label="Selected city forecast">
                <strong>{selected.city} · Day {selected.lead_day}</strong>
                <span>{number(selected.forecast_rainfall_mm)} mm · {percentage(selected.bust_probability)} bust probability</span>
                <Risk row={selected} />
                <span>Valid through {utc(selected.forecast_valid_utc)}</span>
              </div>}
            </IndiaMap>
            <div className="map-legend" aria-label="Risk legend"><Risk row={{ risk_level: "BUST_FLAGGED" }} /><Risk row={{ risk_level: "BELOW_THRESHOLD" }} /></div>
          </Panel>
          <div className="stack">
            <Panel title="Cities">{<div className="map-cities">{features.map(({ properties: row }) => <button key={row.city} aria-pressed={row.city === city} onClick={() => setCity(row.city)}>
              <span>{row.city}</span><strong>{percentage(row.bust_probability)}</strong>
            </button>)}</div>}</Panel>
            {selected && <Panel title={selected.city} subtitle={`Lead day ${selected.lead_day}`}>
              <div className="map-details" aria-live="polite"><Risk row={selected} /><dl className="facts">
                <div><dt>Rainfall</dt><dd>{number(selected.forecast_rainfall_mm)} mm</dd></div>
                <div><dt>Bust probability</dt><dd>{percentage(selected.bust_probability)}</dd></div>
                <div><dt>Valid through</dt><dd>{utc(selected.forecast_valid_utc)}</dd></div>
              </dl><button className="primary" onClick={() => navigate("forecast", city, lead)}>Analyze forecast</button></div>
            </Panel>}
          </div>
        </div>
      </>;
    }}</Resource>
  </>;
}
