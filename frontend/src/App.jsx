import React, { useCallback, useEffect, useState } from "react";
import { checkHealth, getLocationRisks, buildPredictionInput } from "./api";
import "./styles.css";
import "./weather-bg.css";
import { REGIONS, getRegion, getDay } from "./data";
import WeatherAudio from "./weather-audio";
import IntroAnimation from "./components/IntroAnimation";
import LocationPicker from "./components/LocationPicker";
import PlaneTearTransition from "./components/PlaneTearTransition";
import WeatherBackground from "./components/WeatherBackground";
import Sidebar from "./components/Sidebar";
import TopNav from "./components/TopNav";
import Dashboard from "./pages/Dashboard";
import BustDetection from "./pages/BustDetection";
import Regime from "./pages/Regime";
import Ensemble from "./pages/Ensemble";
import History from "./pages/History";

/* ============================================================
   Weather -> visual theme mapping.
   The dashboard's colors, panels, typography and background all
   derive from one of 3 dynamic themes (plus a "night" variant of
   the dark theme for after-dark clear skies):
     "sunny"   -> bright clean light theme  (clear-day)
     "monsoon" -> deep-blue dynamic rain theme (rain, storm)
     "cloudy"  -> muted grey-blue professional theme (cloudy)
     "night"   -> dark starry variant of monsoon (clear-night)
   ============================================================ */
const WEATHER_THEME = {
  "clear-day": "sunny",
  "clear-night": "night",
  cloudy: "cloudy",
  rain: "monsoon",
  storm: "monsoon",
};

/* ============================================================
   App shell.

   Opening flow (stage):
     "video"           -> real Earth video intro (ForSURE brand)
     "location"        -> monochromatic India map with state borders
     "plane-tear"      -> supersonic airliner takes off and smoothly
                          slices through the page with no seam highlight
     "app"             -> normal dashboard with weather-reactive UI
   ============================================================ */
export default function App() {
  const [stage, setStage] = useState("video");
  const [regionId, setRegionId] = useState(REGIONS[0].id);
  const [activePage, setActivePage] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [audioOn, setAudioOn] = useState(false);
  const [locationRisks, setLocationRisks] = useState({});

useEffect(() => {
  checkHealth()
    .then((data) => {
      console.log("Backend connected:", data);

      const points = REGIONS.map((region) => {
        const dayData = getDay(region.id, 1);

        return buildPredictionInput(
          region,
          dayData,
          1
        );
      });

      return getLocationRisks(points);
    })
    .then((data) => {
      const riskMap = {};

      data.results.forEach((result) => {
        const key = `${result.latitude.toFixed(4)},${result.longitude.toFixed(4)}`;
        riskMap[key] = result;
      });

      setLocationRisks(riskMap);

      console.log("Real ML location risks:", data.results);
    })
    .catch((error) => {
      console.error("Backend connection / location risk failed:", error);
    });
}, []);

  const region = getRegion(regionId);
  const theme = WEATHER_THEME[region.weather] || "monsoon";
  const day1 = getDay(regionId, 1);
  const rainMm = day1?.rainCorrected || (region.weather === "storm" ? 65 : region.weather === "rain" ? 32 : 0);
  const bustProbability = day1?.bustProbability ?? 30;
  const rainIntensity = region.weather === "storm" ? 1.5 : (bustProbability > 45 ? 0.6 : Math.max(0.5, rainMm / 28));

  const handleSelectRegion = useCallback((id) => setRegionId(id), []);
  const handleNavigate = useCallback((page) => setActivePage(page), []);
  const handleToggleAudio = useCallback(() => setAudioOn(WeatherAudio.toggle()), []);

  const handleVideoDone = useCallback(() => setStage("location"), []);
  const handlePickLocation = useCallback((id) => {
    setRegionId(id);
    setStage("plane-tear");
  }, []);
  const handleTearComplete = useCallback(() => {
    setStage("app");
  }, []);

  const dashboardMounted = stage === "plane-tear" || stage === "app";

  /* Sync weather audio ambience with rainfall heaviness & thunder ducking */
  useEffect(() => {
    if (dashboardMounted) WeatherAudio.setWeather(region.weather, rainIntensity);
  }, [region.weather, rainIntensity, dashboardMounted]);

  let Page;
  switch (activePage) {
    case "bust":
      Page = <BustDetection regionId={regionId} />;
      break;
    case "regime":
      Page = <Regime regionId={regionId} />;
      break;
    case "ensemble":
      Page = <Ensemble regionId={regionId} />;
      break;
    case "history":
      Page = <History regionId={regionId} />;
      break;
    default:
      Page = <Dashboard regionId={regionId} onNavigate={handleNavigate} onSelectRegion={handleSelectRegion} />;
  }

  return (
    <div className="fd-app" data-weather={region.weather} data-theme={theme}>
      {dashboardMounted && (
        <>
          <WeatherBackground
            weather={region.weather}
            rainMm={rainMm}
            bustProbability={bustProbability}
          />
          <div className={`app-shell${sidebarOpen ? " sidebar-visible" : " sidebar-hidden"}`}>
            <Sidebar
              selectedId={regionId}
              onSelect={handleSelectRegion}
              open={sidebarOpen}
              onToggle={() => setSidebarOpen((v) => !v)}
              locationRisks={locationRisks}
            />
            <div className="main">
              <TopNav
                activePage={activePage}
                onNavigate={handleNavigate}
                sidebarOpen={sidebarOpen}
                onToggleSidebar={() => setSidebarOpen((v) => !v)}
                audioOn={audioOn}
                onToggleAudio={handleToggleAudio}
              />
              {Page}
            </div>
          </div>
        </>
      )}
      {stage === "video" && <IntroAnimation onFinish={handleVideoDone} />}
      <LocationPicker show={stage === "location"} onPick={handlePickLocation} />
      {stage === "plane-tear" && (
        <PlaneTearTransition selectedId={regionId} onComplete={handleTearComplete} />
      )}
    </div>
  );
}
