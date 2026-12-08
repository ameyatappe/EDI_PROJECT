import React from "react";
import { api } from "../api";
import { Cycle, LeadSelect, Panel, Resource, Risk, Title, number, percentage, useResource } from "../components/ForecastUI";

export default function Dashboard({ lead, setLead, navigate, model }) {
  const overview = useResource(`dashboard/${lead}`, (signal) => api.dashboard(lead, signal));
  return <>
    <Title title="Forecast overview" description="Calibrated rainfall forecast bust risk for the five evaluated cities.">
      <LeadSelect lead={lead} onChange={setLead} />
    </Title>
    <Resource state={overview} label="Forecast overview">{({ results: rows }) => {
      if (!rows.length) return <div className="state">No forecasts for this lead.</div>;
      const flagged = rows.filter((r) => r.is_bust);
      const first = rows[0];
      return <>
        <Cycle record={first} />
        <div className="summary-grid">
          <div className="summary"><span>Cities covered</span><strong>{rows.length}</strong><small>Day {lead} forecasts</small></div>
          <div className="summary"><span>Bust flags</span><strong>{flagged.length}<em> / {rows.length}</em></strong><small>Threshold {percentage(first.probability_threshold)}</small></div>
          <div className="summary"><span>Highest predicted risk</span><strong>{percentage(Math.max(...rows.map((r) => r.bust_probability)))}</strong><small>{[...rows].sort((a, b) => b.bust_probability - a.bust_probability)[0].city}</small></div>
          <div className="summary"><span>Model version</span><strong className="version">{first.model_version}</strong><small>{model.data?.classifier || "Model information unavailable"}</small></div>
        </div>
        <Panel title="City forecasts" subtitle={`Forecast rainfall totals and model classifications for day ${lead}.`}>
          <div className="table-wrap"><table><thead><tr><th>City</th><th>Rainfall</th><th>Bust probability</th><th>Classification</th><th><span className="sr-only">Details</span></th></tr></thead>
            <tbody>{rows.map((row) => <tr key={row.city}><th scope="row">{row.city}</th><td>{number(row.forecast_rainfall_mm)} mm</td><td><strong>{percentage(row.bust_probability)}</strong></td><td><Risk row={row} /></td>
              <td><button className="text-button" onClick={() => navigate("forecast", row.city, row.lead_day)}>Analyze <span aria-hidden="true">→</span><span className="sr-only"> {row.city}</span></button></td></tr>)}</tbody>
          </table></div>
        </Panel>
        <Panel title="Bust-risk indicators" subtitle="Research demonstration flags for the selected lead.">
          {flagged.length ? <ul className="alert-list">{flagged.map((row) => <li key={row.city}>
            <div><strong>{row.city}</strong><p>Day {row.lead_day} · {percentage(row.bust_probability)} probability · {number(row.forecast_rainfall_mm)} mm</p></div>
            <button className="text-button" onClick={() => navigate("forecast", row.city, row.lead_day)}>View explanation <span aria-hidden="true">→</span></button>
          </li>)}</ul> : <div className="empty-inline">No forecasts are flagged for day {lead} in this cycle.</div>}
        </Panel>
      </>;
    }}</Resource>
  </>;
}
