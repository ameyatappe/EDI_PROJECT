import React, { useState } from "react";
import { api } from "../api";
import { DEMO_INIT, useForecastSelection } from "../forecastContext";
import { CitySelect, Cycle, LeadSelect, Panel, Resource, Risk, Title, number, percentage, utc, useResource } from "../components/ForecastUI";

function RainfallComparison({ row }) {
  const amounts = [["Issued IFS forecast", row.forecast_rainfall_mm], ["ERA5 gridded reanalysis", row.era5_rainfall_mm]];
  const max = Math.max(1, ...amounts.map(([, amount]) => amount));
  return <div className="comparison" role="group" aria-label="24-hour rainfall comparison">
    {amounts.map(([label, amount]) => <div key={label}><span>{label}</span><strong>{number(amount)} mm</strong>
      <div className="comparison-track" aria-hidden="true"><i style={{ width: `${amount / max * 100}%` }} /></div>
    </div>)}
  </div>;
}

export default function History({ cities }) {
  const { city, lead, setCity, setLead, cycle } = useForecastSelection();
  const [selectedInit, setInit] = useState(null);
  const init = selectedInit ?? (cycle.data?.mode === "replay" ? cycle.data.init : DEMO_INIT);
  const history = useResource(init ? `history/${city}/${init}/${lead}` : null,
    (signal) => api.history(city, init, lead, signal));
  return <>
    <Title title="Historical analysis" description="Compare issued forecasts against ERA5 gridded reanalysis for the same verification window.">
      <CitySelect city={city} cities={cities} onChange={setCity} />
      <label className="field"><span>Initialization date (UTC)</span><input type="date" value={init} onChange={(event) => setInit(event.target.value)} /></label>
      <LeadSelect lead={lead} onChange={setLead} />
    </Title>
    {!init && <div className="state">Choose an initialization date.</div>}
    <Resource state={history} label="Historical record">{({ results }) => {
      const row = results[0];
      if (!row) return <div className="state" role="status"><strong>No matching historical record</strong><span>Choose another initialization, city, or lead.</span></div>;
      return <>
        <Cycle record={row} />
        <div className="two-col">
          <Panel title="Rainfall verification" subtitle={`${row.city} · Day ${row.lead_day}`}>
            <RainfallComparison row={row} />
            <dl className="facts inset historical-errors"><div><dt>Signed error (ERA5 minus forecast)</dt><dd>{row.signed_rainfall_error_mm > 0 ? "+" : ""}{number(row.signed_rainfall_error_mm)} mm</dd></div>
              <div><dt>Absolute error</dt><dd>{number(row.absolute_rainfall_error_mm)} mm</dd></div>
              <div><dt>Actual bust</dt><dd><span className={`pill ${row.actual_bust ? "flagged" : "below"}`}>{row.actual_bust ? "Bust verified against ERA5" : "No bust against ERA5"}</span></dd></div></dl>
          </Panel>
          <Panel title="Retrospective classification" subtitle="The archived rainfall forecast was issued on the displayed cycle. The AI score was computed retrospectively.">
            <div className="history-score"><strong>{percentage(row.bust_probability)}</strong><Risk row={row} /></div>
            <dl className="facts inset">
              <div><dt>Verification start</dt><dd>{utc(row.accumulation_start_utc)}</dd></div>
              <div><dt>Verification end</dt><dd>{utc(row.accumulation_end_utc)}</dd></div>
              <div><dt>Dataset partition</dt><dd className="capitalize">{row.split}</dd></div>
              {row.quality_flag === "different_source_grid_cells" && <div><dt>Grid quality note</dt><dd>Forecast and ERA5 grid cells differ</dd></div>}
            </dl>
          </Panel>
        </div>
      </>;
    }}</Resource>
  </>;
}
