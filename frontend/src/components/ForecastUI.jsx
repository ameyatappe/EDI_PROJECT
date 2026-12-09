import React, { useEffect, useId, useState } from "react";
import { forecastWindowStatus } from "../forecastTiming.js";

export function useResource(key, load) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  useEffect(() => {
    if (!key) return;
    const controller = new AbortController();
    load(controller.signal).then(
      (data) => { if (!controller.signal.aborted) setResult({ key, attempt, data }); },
      (error) => { if (!controller.signal.aborted) setResult({ key, attempt, error }); },
    );
    return () => controller.abort();
    // The resource key represents all parameters used by load.
  }, [key, attempt]);
  const current = key && result?.key === key && result.attempt === attempt ? result : null;
  return { data: current?.data, error: current?.error, loading: Boolean(key && !current),
    retry: () => setAttempt((value) => value + 1) };
}

export function Resource({ state, label, children }) {
  if (state.loading) return <div className="state" role="status"><span className="spinner" aria-hidden="true" /> Loading {label}…</div>;
  if (state.error) return <div className="state error" role="alert"><strong>{label} unavailable</strong><span>{state.error.message}</span><button onClick={state.retry}>Try again</button></div>;
  return state.data ? children(state.data) : null;
}

export const number = (value, places = 1) => Number.isFinite(value) ?
  new Intl.NumberFormat("en", { maximumFractionDigits: places }).format(value) : "—";
export const percentage = (value, places = 1) => Number.isFinite(value) ? `${number(value * 100, places)}%` : "—";
export const utc = (value) => value ? `${new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
}).format(new Date(value))} UTC` : "—";

export function originLabel(origin) {
  if (!origin) return "Unavailable";
  if (origin.mode === "historical_replay") return "Historical replay";
  if (origin.mode === "retrospective") return "Retrospective";
  if (origin.delivery === "cache_fallback") return origin.freshness === "older_cycle" ? "Older cycle fallback" : "Stale cache fallback";
  if (origin.delivery === "cache") return "Cached retrieval";
  return origin.mode === "current" ? "Provider retrieval" : "Unverified inputs";
}

const windowLabels = {
  elapsed: "Window elapsed",
  in_progress: "Window in progress",
  upcoming: "Window upcoming",
};

export function ForecastWindow({ record, onlyElapsed = false }) {
  const [, refresh] = useState(0);
  const status = forecastWindowStatus(record);
  const boundary = status === "upcoming" ? record.accumulation_start_utc
    : status === "in_progress" ? record.accumulation_end_utc || record.forecast_valid_utc : null;
  useEffect(() => {
    if (!boundary) return;
    const delay = Math.max(0, Date.parse(boundary) - Date.now());
    const timer = setTimeout(() => refresh((value) => value + 1), Math.min(delay + 10, 2147483647));
    return () => clearTimeout(timer);
  }, [boundary]);
  if (!windowLabels[status] || (onlyElapsed && status !== "elapsed")) return null;
  return <span className={onlyElapsed ? "window-elapsed" : `pill ${status === "elapsed" ? "caution" : "mode"}`}>
    {windowLabels[status]}
  </span>;
}

function ageAtResponse(seconds) {
  if (!Number.isFinite(seconds)) return "";
  const minutes = Math.floor(seconds / 60);
  const age = minutes >= 60 ? `${Math.floor(minutes / 60)}h ${minutes % 60}m`
    : minutes ? `${minutes}m` : "<1m";
  return ` (${age} old when loaded)`;
}

export function Cycle({ record }) {
  const origin = record.data_origin;
  return <div className="cycle">
    <span className={`pill ${origin?.delivery === "cache_fallback" ? "caution" : "mode"}`}>{originLabel(origin)}</span>
    <span>Initialized <strong>{utc(record.forecast_init_utc)}</strong>{ageAtResponse(record.initialization_age_seconds)}</span>
    {origin?.fetched_at_utc && <span>Retrieved {utc(origin.fetched_at_utc)}{ageAtResponse(origin.retrieval_age_seconds)}
      {origin.retrieval_freshness && ` ? ${origin.retrieval_freshness} when loaded`}</span>}
    {origin?.mode === "current" && <ForecastWindow record={record} />}
  </div>;
}

export function Risk({ row }) {
  const tone = row?.risk_level === "BUST_FLAGGED" ? "flagged" :
    row?.risk_level === "BELOW_THRESHOLD" ? "below" : "unknown";
  return <span className={`pill ${tone}`}><i aria-hidden="true" />
    {tone === "flagged" ? "Bust flagged" : tone === "below" ? "Below threshold" : "Unavailable"}
  </span>;
}

export function Select({ label, value, onChange, options }) {
  const id = useId();
  return <label className="field" htmlFor={id}><span>{label}</span><select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
    {options.map((option) => {
      const [key, name] = Array.isArray(option) ? option : [option, option];
      return <option key={key} value={key}>{name}</option>;
    })}
  </select></label>;
}

export const leadOptions = Array.from({ length: 7 }, (_, index) => [index + 1, `Day ${index + 1}`]);
export function LeadSelect({ lead, onChange }) {
  return <Select label="Forecast lead" value={lead} onChange={(value) => onChange(Number(value))} options={leadOptions} />;
}
export function CitySelect({ cities, city, onChange }) {
  return <Select label="City" value={city} onChange={onChange} options={cities.length ? cities : [city]} />;
}

export function Title({ title, description, children }) {
  return <div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div>{children && <div className="filters">{children}</div>}</div>;
}

export function Panel({ title, subtitle, children, action }) {
  return <section className="panel"><header className="panel-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</header>{children}</section>;
}
