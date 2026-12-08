import React from "react";
import Earth from "./Earth";

export default function IntroAnimation({ explore, skip, leaving }) {
  return <section className={`cinematic intro-scene ${leaving ? "scene-leaving" : ""}`}>
    <header className="intro-header"><span className="intro-brand">ForSURE</span><button className="glass-action" onClick={skip}>Skip introduction <span aria-hidden="true">↗</span></button></header>
    <div className="intro-content"><div className="intro-copy">
      <p className="weather-kicker">ForSURE · Forecast intelligence</p>
      <h1>Beyond forecasting.<br /><em>Understand its reliability.</em></h1>
      <p className="intro-description">Explore rainfall forecasts and AI-estimated bust risk across five Indian cities.</p>
      <button className="cinema-primary" onClick={explore}>Explore Forecasts <span aria-hidden="true">→</span></button>
    </div><Earth /></div>
    <footer className="intro-footer"><span>ECMWF IFS · ERA5 verification reference</span><span>Earth imagery · NASA GSFC</span></footer>
  </section>;
}
