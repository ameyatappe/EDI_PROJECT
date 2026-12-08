import React, { useEffect, useState } from "react";
import { api } from "./api";
import { useResource } from "./components/ForecastUI";
import Dashboard from "./pages/Dashboard";
import RiskMap from "./pages/RiskMap";
import BustDetection from "./pages/BustDetection";
import History from "./pages/History";
import Performance from "./pages/Performance";
import "./operations.css";

const pages = [
  ["overview", "Overview", "◫", Dashboard],
  ["map", "Regional Risk Map", "⌖", RiskMap],
  ["forecast", "AI Forecast Analysis", "≋", BustDetection],
  ["history", "Historical Analysis", "↶", History],
  ["performance", "Model Performance", "▥", Performance],
];

function activePage() {
  const name = window.location.hash.replace(/^#\//, "");
  return pages.some(([key]) => key === name) ? name : "overview";
}

export default function App() {
  const [page, setPage] = useState(activePage);
  const [city, setCity] = useState("Pune");
  const [lead, setLead] = useState(1);
  const health = useResource("health", api.health);
  const model = useResource("model", api.model);
  useEffect(() => {
    const listener = () => setPage(activePage());
    window.addEventListener("hashchange", listener);
    return () => window.removeEventListener("hashchange", listener);
  }, []);
  useEffect(() => { window.scrollTo(0, 0); }, [page]);
  const pageInfo = pages.find(([key]) => key === page);
  const Page = pageInfo[3];

  function navigate(next, nextCity, nextLead) {
    if (nextCity) setCity(nextCity);
    if (nextLead) setLead(nextLead);
    window.location.hash = `/${next}`;
    setPage(next);
  }

  return <div className="shell">
    <a className="skip" href="#main" onClick={(event) => {
      event.preventDefault(); document.getElementById("main").focus();
    }}>Skip to content</a>
    <aside className="sidebar">
      <a className="brand" href="#/overview"><span className="brand-mark" aria-hidden="true">F</span><span>ForSURE<small>Forecast intelligence</small></span></a>
      <nav aria-label="Main navigation">
        {pages.map(([key, name, icon]) => <a key={key} href={`#/${key}`} aria-current={page === key ? "page" : undefined}>
          <span className="nav-icon" aria-hidden="true">{icon}</span>{name}</a>)}
      </nav>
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
        <Page city={city} lead={lead} setCity={setCity} setLead={setLead} navigate={navigate}
          cities={model.data?.supported_cities || []} health={health} model={model} />
        <footer><span>ForSURE · ECMWF IFS HRES via Open-Meteo</span><span>Verification reference: ECMWF ERA5 gridded reanalysis</span></footer>
      </div>
    </main>
  </div>;
}
