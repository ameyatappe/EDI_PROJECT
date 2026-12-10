import React from "react";
import { useForecastResource, useForecastSelection } from "../forecastContext";
import { CitySelect, Cycle, ForecastWindow, LeadSelect, Panel, Resource, Risk, Title, number, percentage, utc } from "../components/ForecastUI";
import WeatherBackground from "../components/WeatherBackground";
import LeadTimeGraph from "../components/LeadTimeGraph";
import { weatherCondition } from "../weather";

import { useCurrentWeather, CurrentReading } from "../components/CurrentReading";

function WeatherIcon({ theme }) {
  const rain = ["drizzle", "rain", "heavy"].includes(theme);
  return <svg className={`weather-symbol symbol-${theme}`} viewBox="0 0 32 32" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    {(theme === "clear" || theme === "partly") && <g className="symbol-sun" transform={theme === "partly" ? "translate(-4 -4) scale(.87)" : undefined}>
      <circle cx="16" cy="16" r="5" /><path d="M16 4v3m0 18v3M4 16h3m18 0h3M7.5 7.5l2 2m13 13 2 2m0-17-2 2m-13 13-2 2" />
    </g>}
    {theme !== "clear" && theme !== "neutral" && <path className="symbol-cloud" d="M8 22a4.5 4.5 0 1 1 .7-8.9 6.7 6.7 0 0 1 12.9 1.5A3.8 3.8 0 1 1 23 22Z" />}
    {rain && <path className="symbol-rain" d={theme === "drizzle" ? "m14 25-1.6 3m6-3-1.6 3" : "m11 25-1.6 3m6-3-1.6 3m6-3-1.6 3"} />}
    {theme === "neutral" && <path d="M10 16h12" />}
  </svg>;
}

export default function Dashboard({ cities, navigate, model }) {
  const { city, setCity, lead, setLead, cycle, mode } = useForecastSelection();
  const current = useCurrentWeather(mode === "current" ? city : null);
  const forecast = useForecastResource(`dashboard/${city}/${lead}`, async (client, signal) => {
    const [forecast, overview] = await Promise.all([client.forecast(city, signal), client.dashboard(lead, signal)]);
    const selected = forecast.results.find((row) => row.lead_day === lead);
    const citySummary = overview.results.find((row) => row.city === city);
    if (!citySummary || !selected || ["forecast_rainfall_mm", "is_bust", "risk_level"]
      .some((key) => citySummary[key] !== selected[key]) ||
      Math.abs(citySummary.bust_probability - selected.bust_probability) > 1e-12) {
      throw new Error("City and regional results disagree for the selected forecast.");
    }
    return { results: forecast.results, selected, rows: overview.results };
  });
  const selected = forecast.data?.selected;
  const rows = forecast.data?.rows ?? [];
  const flagged = rows.filter((row) => row.is_bust);
  const [theme, condition] = weatherCondition(selected);
  return <>
    <WeatherBackground key={mode + city} theme={mode === "current" ? (current.status === "fresh" ? current.data.theme : "neutral") : cycle.loading || forecast.loading ? null : theme} />
    <Title title={city} description="Forecast outlook and AI-estimated bust risk.">
      <CitySelect city={city} cities={cities} onChange={setCity} />
      <LeadSelect lead={lead} onChange={setLead} />
    </Title>
    {mode === "current" && <CurrentReading city={city} reading={current} />}
    <Resource state={forecast} label="Forecast dashboard">{({ results }) => <>
      <Cycle record={selected} />
      <div className="weather-hero">
        <section className="weather-reading" aria-label="Selected day weather">
          <p className="weather-kicker">Day {lead} · Representative forecast conditions</p>
          <div className="reading-temperature">{Number.isFinite(selected.weather?.temperature_mean_c) ? <>{number(selected.weather.temperature_mean_c, 0)}<sup>°C</sup></> : "—"}</div>
          <h2>{condition}</h2>
          <p>Daily mean · High {number(selected.weather?.temperature_max_c)}° · Low {number(selected.weather?.temperature_min_c)}°</p>
          <p>Valid through {utc(selected.forecast_valid_utc)}</p>
          <dl className="weather-facts"><div><dt>Rainfall</dt><dd>{number(selected.forecast_rainfall_mm)} mm</dd></div>
            <div><dt>Mean humidity</dt><dd>{Number.isFinite(selected.weather?.humidity_mean_pct) ? `${number(selected.weather.humidity_mean_pct, 0)}%` : "—"}</dd></div>
            <div><dt>Mean wind</dt><dd>{Number.isFinite(selected.weather?.wind_mean_ms) ? `${number(selected.weather.wind_mean_ms)} m/s` : "—"}</dd></div></dl>
        </section>
        <section className={`risk-glass ${selected.is_bust ? "risk-glass-flagged" : ""}`}><h2>AI forecast bust risk</h2><strong>{percentage(selected.bust_probability)}</strong><Risk row={selected} />
          <p>Chance of a rainfall forecast error above 20 mm over 24 hours relative to ERA5. A low score carries no accuracy or safety guarantee.</p>
          <button className="glass-action" onClick={() => navigate("forecast", city, lead)}>View AI explanation →</button>
        </section>
      </div>
      <div className="two-col weather-outlook">
        <Panel title="Seven-day weather outlook" subtitle="Daily temperatures and accumulated rainfall.">
          <div className="daily-strip">{results.map((row) => <button key={row.lead_day} aria-pressed={row.lead_day === lead} onClick={() => setLead(row.lead_day)}>
            <strong>D{row.lead_day}</strong><WeatherIcon theme={weatherCondition(row)[0]} />
            <span aria-label="High and low temperatures">{Number.isFinite(row.weather?.temperature_max_c) ? `${number(row.weather.temperature_max_c, 0)}°` : "—"} <em>{Number.isFinite(row.weather?.temperature_min_c) ? `${number(row.weather.temperature_min_c, 0)}°` : "—"}</em></span>
            <small>{number(row.forecast_rainfall_mm)} mm</small>
            {row.data_origin.mode === "current" && <ForecastWindow record={row} onlyElapsed />}<span className="sr-only">{weatherCondition(row)[1]}</span>
          </button>)}</div>
        </Panel>
        <Panel title="Seven-day AI risk" subtitle="Calibrated bust probability and classification threshold.">
          <LeadTimeGraph rows={results} metric="bust_probability" lead={lead} onSelect={setLead} />
        </Panel>
      </div>
        <div className="summary-grid">
          <div className="summary"><span>Cities covered</span><strong>{rows.length}</strong><small>Day {lead} forecasts</small></div>
          <div className="summary"><span>Bust flags</span><strong>{flagged.length}<em> / {rows.length}</em></strong><small>Threshold {percentage(selected.probability_threshold)}</small></div>
          <div className="summary"><span>Highest predicted risk</span><strong>{percentage(Math.max(...rows.map((r) => r.bust_probability)))}</strong><small>{[...rows].sort((a, b) => b.bust_probability - a.bust_probability)[0].city}</small></div>
          <div className="summary"><span>Model version</span><strong className="version">{selected.model_version}</strong><small>{model.data?.classifier || "Model information unavailable"}</small></div>
        </div>
        <Panel title="City forecasts" subtitle={`Forecast rainfall totals and model classifications for day ${lead}.`}>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="City forecast table"><table><thead><tr><th>City</th><th>Rainfall</th><th>Bust probability</th><th>Classification</th><th><span className="sr-only">Details</span></th></tr></thead>
            <tbody>{rows.map((row) => <tr key={row.city}><th scope="row">{row.city}</th><td>{number(row.forecast_rainfall_mm)} mm</td><td><strong>{percentage(row.bust_probability)}</strong></td><td><Risk row={row} /></td>
              <td><button className="text-button" onClick={() => navigate("forecast", row.city, row.lead_day)}>Analyze <span aria-hidden="true">→</span><span className="sr-only"> {row.city}</span></button></td></tr>)}</tbody>
          </table></div>
        </Panel>
        <Panel title="Bust-risk indicators" subtitle="Research demonstration flags for the selected lead.">
          {flagged.length ? <ul className="alert-list">{flagged.map((row) => <li key={row.city}>
            <div><strong>{row.city}</strong><p>Day {row.lead_day} · {percentage(row.bust_probability)} bust probability · {number(row.forecast_rainfall_mm)} mm</p></div>
            <button className="text-button" onClick={() => navigate("forecast", row.city, row.lead_day)}>View explanation <span aria-hidden="true">→</span></button>
          </li>)}</ul> : <div className="empty-inline">No forecasts are flagged for day {lead} in this cycle.</div>}
        </Panel>
    </>}</Resource>
  </>;
}
