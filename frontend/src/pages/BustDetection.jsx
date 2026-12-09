import React from "react";
import { useForecastResource, useForecastSelection } from "../forecastContext";
import LeadTimeGraph from "../components/LeadTimeGraph";
import { CitySelect, Cycle, ForecastWindow, Panel, Resource, Risk, Title, number, percentage, utc } from "../components/ForecastUI";

const labels = {
  lead_day: ["Forecast lead", "days"], valid_month: ["Valid month", ""], valid_day_of_year: ["Valid day of year", ""],
  forecast_rainfall_mm: ["Forecast rainfall", "mm"], forecast_temperature_mean_c: ["Mean temperature", "°C"],
  forecast_temperature_min_c: ["Minimum temperature", "°C"], forecast_temperature_max_c: ["Maximum temperature", "°C"],
  forecast_humidity_mean_pct: ["Mean relative humidity", "%"], forecast_msl_pressure_mean_hpa: ["Mean sea-level pressure", "hPa"],
  forecast_wind_mean_ms: ["Mean wind speed", "m/s"], forecast_wind_max_ms: ["Maximum wind speed", "m/s"],
  forecast_cloud_mean_pct: ["Mean cloud cover", "%"],
};

function Explain({ row }) {
  const state = useForecastResource(`explain/${row.city}/${row.lead_day}`,
    (client, signal) => client.explain(row.city, row.lead_day, signal));
  return <Resource state={state} label="Model explanation">{({ prediction, explanation: x }) => {
    if (prediction.forecast_init_utc !== row.forecast_init_utc || prediction.lead_day !== row.lead_day) {
      return <div className="state error" role="alert">The explanation belongs to a different forecast selection.</div>;
    }
    const max = Math.max(...x.features.map(({ contribution }) => Math.abs(contribution)), 0.001);
    const global = Object.entries(x.global_importance).sort((a, b) => b[1] - a[1]);
    const globalMax = Math.max(...global.map(([, value]) => value), 0.001);
    return <>
      <Panel title={`Local explanation · Day ${row.lead_day}`} subtitle="LinearSHAP · Raw model log-odds before calibration">
        <div className="explain-lede">
          <p>SHAP describes how the model scored these forecast inputs. Positive contributions raise the model score and negative contributions lower it relative to the training feature mean.</p>
          <dl className="inline-facts"><div><dt>Base value</dt><dd>{number(x.base_value, 3)}</dd></div>
            <div><dt>Raw model score</dt><dd>{number(x.raw_model_output, 3)}</dd></div></dl>
        </div>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="SHAP contribution table"><table className="shap-table"><thead><tr><th>Feature</th><th>Forecast value</th><th>Signed contribution</th><th><span className="sr-only">Contribution magnitude</span></th></tr></thead>
          <tbody>{x.features.map(({ name, value, contribution }) => {
            const [label, unit] = labels[name] || [name, ""];
            return <tr key={name}><th scope="row">{label}</th><td>{number(value, 2)} {unit}</td><td>{contribution > 0 ? "+" : ""}{number(contribution, 3)}</td>
              <td className="diverging-cell"><div className="diverging" aria-hidden="true"><span style={{
                width: `${Math.abs(contribution) / max * 50}%`,
                [contribution < 0 ? "right" : "left"]: "50%",
              }} className={contribution < 0 ? "negative" : "positive"} /></div></td></tr>;
          })}</tbody></table></div>
      </Panel>
      <Panel title="Global feature importance" subtitle="Mean absolute contribution on the raw model log-odds scale.">
        <ol className="importance">{global.map(([name, value]) => <li key={name}>
          <span>{labels[name]?.[0] || name}</span><span className="importance-track" aria-hidden="true"><i style={{ width: `${value / globalMax * 100}%` }} /></span><strong>{number(value, 3)}</strong>
        </li>)}</ol>
      </Panel>
    </>;
  }}</Resource>;
}

export default function BustDetection({ cities }) {
  const { city, lead, setCity, setLead } = useForecastSelection();
  const forecast = useForecastResource(`forecast/${city}`, (client, signal) => client.forecast(city, signal));
  return <>
    <Title title="AI forecast analysis" description="Explore seven-day rainfall, calibrated bust risk, and the model’s explanation.">
      <CitySelect city={city} cities={cities} onChange={setCity} />
    </Title>
    <Resource state={forecast} label="Seven-day forecast">{({ results: rows }) => {
      if (!rows.length) return <div className="state">No forecasts are available for this city.</div>;
      const selected = rows.find((row) => row.lead_day === lead);
      return <>
        <Cycle record={selected || rows[0]} />
        <div className="two-col">
          <Panel title="Daily forecast rainfall" subtitle="24-hour accumulation · mm"><LeadTimeGraph metric="forecast_rainfall_mm" rows={rows} lead={lead} onSelect={setLead} /></Panel>
          <Panel title="Calibrated bust probability" subtitle="Probability of an absolute 24-hour error above 20 mm relative to ERA5"><LeadTimeGraph metric="bust_probability" rows={rows} lead={lead} onSelect={setLead} /></Panel>
        </div>
        <Panel title="Daily forecast details" subtitle="Choose a lead to view its local explanation.">
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Daily forecast table"><table><thead><tr><th>Lead</th><th>Valid through</th><th>Rainfall</th><th>Bust probability</th><th>Classification</th></tr></thead>
            <tbody>{rows.map((row) => <tr key={row.lead_day} className={row.lead_day === lead ? "row-selected" : undefined}>
              <th scope="row"><button className="text-button" aria-pressed={row.lead_day === lead} onClick={() => setLead(row.lead_day)}>Day {row.lead_day}</button></th>
              <td>{utc(row.forecast_valid_utc)}{row.data_origin.mode === "current" && <ForecastWindow record={row} onlyElapsed />}</td><td>{number(row.forecast_rainfall_mm)} mm</td><td>{percentage(row.bust_probability)}</td><td><Risk row={row} /></td>
            </tr>)}</tbody></table></div>
        </Panel>
        {selected && <Explain row={selected} />}
      </>;
    }}</Resource>
  </>;
}
