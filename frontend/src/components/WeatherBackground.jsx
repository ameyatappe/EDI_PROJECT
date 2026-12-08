import React, { useEffect, useState } from "react";

function Layer({ theme }) {
  return <div className={`weather-layer sky-${theme}`} data-theme={theme}>
    <div className="sky-texture" />
    <div className="sky-orb" />
    <div className="sky-cloud one" /><div className="sky-cloud two" />
    {["drizzle", "rain", "heavy", "storm"].includes(theme) && <div className="sky-rain" />}
    {theme === "storm" && <div className="sky-flash" />}
  </div>;
}

export default function WeatherBackground({ theme = "neutral" }) {
  const [layers, setLayers] = useState({ current: theme ?? "neutral", previous: null });
  const [paused, setPaused] = useState(document.hidden);
  useEffect(() => {
    function visibility() { setPaused(document.hidden); }
    document.addEventListener("visibilitychange", visibility);
    return () => document.removeEventListener("visibilitychange", visibility);
  }, []);
  useEffect(() => {
    if (theme == null) return;
    setLayers(({ current, previous }) => current === theme ? { current, previous } : { current: theme, previous: current });
    const cleanup = setTimeout(() => setLayers({ current: theme, previous: null }), 580);
    return () => clearTimeout(cleanup);
  }, [theme]);
  return <div className={`weather-background ${paused ? "motion-paused" : ""}`} aria-hidden="true">
    {layers.previous && <Layer key={layers.previous} theme={layers.previous} />}
    <Layer key={layers.current} theme={layers.current} />
  </div>;
}
