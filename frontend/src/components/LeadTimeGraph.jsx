import React from "react";
import { number, percentage } from "./ForecastUI";

export default function LeadTimeGraph({ rows, metric, lead, onSelect }) {
  const probability = metric === "bust_probability";
  const threshold = probability ? rows[0].probability_threshold : null;
  const maxValue = Math.max(...rows.map((row) => row[metric]), threshold ?? 0);
  const max = probability ? Math.min(1, Math.max(0.1, maxValue * 1.22)) : Math.max(1, maxValue * 1.1);
  const format = probability ? percentage : (value) => `${number(value)} mm`;
  return <div className="chart" role="group" aria-label={probability ? "Bust probability by forecast lead" : "24-hour rainfall by forecast lead"}>
    <div className="chart-scale" aria-hidden="true"><span>{format(max)}</span><span>{format(max / 2)}</span><span>{format(0)}</span></div>
    <div className="chart-body">
      {threshold != null && <span className="chart-threshold" style={{ bottom: `${threshold / max * 100}%` }}>
        <span>{percentage(threshold)} threshold</span>
      </span>}
      <div className="chart-bars">{rows.map((row) => <button key={row.lead_day} className={`chart-bar ${probability && row.is_bust ? "bar-flagged" : ""}`}
        aria-label={`Day ${row.lead_day}: ${format(row[metric])}`} aria-pressed={lead === row.lead_day}
        onClick={() => onSelect(row.lead_day)}>
        <span className="bar-track"><span className="bar-fill" style={{ height: `${row[metric] / max * 100}%` }} /></span>
        <small>D{row.lead_day}</small>
      </button>)}</div>
    </div>
  </div>;
}
