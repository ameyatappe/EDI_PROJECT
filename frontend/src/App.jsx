import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Resource, useResource } from "./components/ForecastUI";
import { DEMO_INIT, ForecastContext } from "./forecastContext";
import Dashboard from "./pages/Dashboard";
import RiskMap from "./pages/RiskMap";
import BustDetection from "./pages/BustDetection";
import History from "./pages/History";
import Performance from "./pages/Performance";
import IntroAnimation from "./components/IntroAnimation";
import LocationPicker from "./components/LocationPicker";
import "./operations.css";
import "./cinematic.css";

const pages = [
  ["overview", "Overview", "◫", Dashboard],
  ["map", "Regional Risk Map", "⌖", RiskMap],
  ["forecast", "AI Forecast Analysis", "≋", BustDetection],
  ["history", "Historical Analysis", "↶", History],
  ["performance", "Model Performance", "▥", Performance],
];

function activePage() {
  const name = window.location.hash.replace(/^#\//, "");
  return name === "cities" || pages.some(([key]) => key === name) ? name : "intro";
}

export default function App() {
  const [page, setPage] = useState(activePage);
  const [city, setCity] = useState(() => {
    const saved = sessionStorage.getItem("forsure-city");
    return ["Pune", "Mumbai", "Delhi", "Chennai", "Guwahati"].includes(saved) ? saved : "Guwahati";
  });
  const [lead, setLead] = useState(1);
  const [leaving, setLeaving] = useState(false);
  const transition = useRef(null);
  const health = useResource("health", api.health);
  const model = useResource("model", api.model);
  const [replayInit, setReplayInit] = useState(DEMO_INIT);
  const [selectedMode, setSelectedMode] = useState(null);
  const liveEnabled = health.data?.forecast_mode === "live";
  const mode = health.data ? (liveEnabled ? (selectedMode ?? "current") : "replay") : null;
  const requestedInit = mode === "replay" ? replayInit : null;
  const cycle = useResource(mode && (mode === "current" || requestedInit) ? `${mode}/${requestedInit}` : null,
    (signal) => api.resolveCycle(mode, requestedInit, signal));
  const selection = { city, setCity, lead, setLead, cycle, mode };
  useEffect(() => {
    const listener = () => setPage(activePage());
    window.addEventListener("hashchange", listener);
    return () => window.removeEventListener("hashchange", listener);
  }, []);
  useEffect(() => {
    window.scrollTo(0, 0);
    setLeaving(false);
    return () => clearTimeout(transition.current);
  }, [page]);
  useEffect(() => { sessionStorage.setItem("forsure-city", city); }, [city]);
  const pageInfo = pages.find(([key]) => key === page);
  const Page = pageInfo?.[3];

  function navigate(next, nextCity, nextLead) {
    if (nextCity) setCity(nextCity);
    if (nextLead) setLead(nextLead);
    window.location.hash = `/${next}`;
    setPage(next);
  }

  function cinematicNavigate(next, nextCity) {
    if (leaving) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      navigate(next, nextCity);
      return;
    }
    setLeaving(true);
    transition.current = setTimeout(() => navigate(next, nextCity), 240);
  }

  if (page === "intro") return <IntroAnimation leaving={leaving} explore={() => cinematicNavigate("cities")} skip={() => navigate("overview")} />;
  if (page === "cities") return <ForecastContext.Provider value={selection}><LocationPicker leaving={leaving}
    open={(value) => cinematicNavigate("overview", value)} back={() => navigate("intro")} /></ForecastContext.Provider>;

  return <ForecastContext.Provider value={selection}><div className={`shell atmosphere-shell ${page === "overview" ? "weather-shell" : "analysis-shell"}`}>
    <a className="skip" href="#main" onClick={(event) => {
      event.preventDefault(); document.getElementById("main").focus();
    }}>Skip to content</a>
    <aside className="sidebar">
      <a className="brand" href="#/intro"><span className="brand-mark" aria-hidden="true">F</span><span>ForSURE<small>Forecast intelligence</small></span></a>
      <nav aria-label="Main navigation">
        {pages.map(([key, name, icon]) => <a key={key} href={`#/${key}`} aria-current={page === key ? "page" : undefined}>
          <span className="nav-icon" aria-hidden="true">{icon}</span>{name}</a>)}
      </nav>
      <a className="city-switch" href="#/cities">⌖ <span>Change city</span></a>
      <div className="sidebar-note"><strong>EDI research demonstration</strong><span>Five evaluated cities · Days 1–7</span></div>
    </aside>
    <main id="main" tabIndex={-1}>
      <header className="topbar"><span>Forecast Bust Detection</span><div className="system">
        <span className={`pill ${health.error ? "caution" : health.data ? "ready" : "unknown"}`}><i aria-hidden="true" />
          {health.error ? "Backend unavailable" : health.data ? "Model ready" : "Checking readiness"}
        </span>
        {health.data?.forecast_mode && <span>{health.data.forecast_mode === "offline" ? "Offline replay enabled" : "Live retrieval enabled"}</span>}
      </div></header>
      <div className="workspace">
        {["overview", "map", "forecast"].includes(page) && <div className="cycle-controls">
          {liveEnabled && <label className="field"><span>Forecast source</span>
            <select value={mode} onChange={(event) => setSelectedMode(event.target.value)}>
              <option value="current">Live forecast</option><option value="replay">Historical replay</option>
            </select></label>}
          {mode === "replay" && <label className="field"><span>Replay initialization (UTC)</span>
            <input type="date" value={replayInit} min="2024-03-14" max="2025-12-31" onChange={(event) => setReplayInit(event.target.value)} /></label>}
          {requestedInit === DEMO_INIT && <span className="pill mode">Selected historical demonstration</span>}
          {mode === "replay" && !requestedInit && <span role="status">Choose a replay initialization date.</span>}
          {mode === "current" && <button className="glass-action" onClick={cycle.retry}>Refresh forecast cycle</button>}
        </div>}
        {["overview", "map", "forecast"].includes(page) && <Resource state={health.error || health.loading ? health : cycle}
          label="Forecast cycle">{() => null}</Resource>}
        <Page navigate={navigate} cities={model.data?.supported_cities || []} model={model} />
        <footer><span>ForSURE · ECMWF IFS HRES via Open-Meteo</span><span>Verification reference: ECMWF ERA5 gridded reanalysis</span></footer>
      </div>
    </main>
  </div></ForecastContext.Provider>;
}
