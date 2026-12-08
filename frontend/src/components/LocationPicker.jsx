import React, { useState } from "react";
import IndiaMap from "./IndiaMap";
import { Cycle, number, percentage, Risk } from "./ForecastUI";
import { useForecastResource, useForecastSelection } from "../forecastContext";
import { weatherCondition } from "../weather";

const locations = [
  ["Pune", 73.8567, 18.5204], ["Mumbai", 72.8777, 19.076], ["Delhi", 77.209, 28.6139],
  ["Chennai", 80.2707, 13.0827], ["Guwahati", 91.7362, 26.1445],
];

export default function LocationPicker({ open, back, leaving }) {
  const { city, setCity, cycle } = useForecastSelection();
  const [search, setSearch] = useState("");
  const state = useForecastResource("intro-cities", (client, signal) => client.map(1, signal));
  const markers = state.data?.features ?? locations.map(([name, lon, lat]) => ({
    geometry: { coordinates: [lon, lat] }, properties: { city: name },
  }));
  const selected = state.data?.features.find(({ properties }) => properties.city === city)?.properties;
  const filtered = locations.filter(([name]) => name.toLowerCase().includes(search.trim().toLowerCase()));
  return <section className={`cinematic picker-scene ${leaving ? "scene-leaving" : ""}`}>
    <header className="intro-header"><span className="intro-brand">ForSURE</span><button className="glass-action" onClick={back}>← Introduction</button></header>
    <div className="picker-grid">
      <div className="picker-map"><IndiaMap markers={markers} city={city} onSelect={setCity} /></div>
      <div className="picker-copy"><p className="weather-kicker">India · Five-city coverage</p><h1>Choose your city.</h1>
        <label className="picker-search">Find a city<input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search five cities" /></label>
        <div className="picker-items">{filtered.map(([name]) => {
          const row = state.data?.features.find(({ properties }) => properties.city === name)?.properties;
          return <button key={name} aria-pressed={city === name} onClick={() => setCity(name)}><strong>{name}</strong><span>{row ? weatherCondition(row)[1] : "Select"}</span></button>;
        })}{!filtered.length && <p>No matching city.</p>}</div>
        {(state.loading || cycle.loading) && <p role="status">Loading forecast summaries…</p>}
        {(state.error || cycle.error) && <p role="status">Forecast preview unavailable. You can still select a city.</p>}
        {selected && <div className="picker-summary"><strong>{city} · Day 1</strong><span>{number(selected.forecast_rainfall_mm)} mm · {percentage(selected.bust_probability)} bust probability</span><Risk row={selected} /><Cycle record={selected} /></div>}
        <button className="cinema-primary" onClick={() => open(city)}>Open {city} forecast <span aria-hidden="true">→</span></button>
      </div>
    </div>
  </section>;
}
