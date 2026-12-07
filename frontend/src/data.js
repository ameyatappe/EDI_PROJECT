/* ============================================================
   Final Destination — shared data layer
   -------------------------------------------------------------
   Self-contained mock/demo dataset shaped exactly like what the
   real PS79 pipeline will eventually produce: region -> per
   lead-day { bustProbability, regime, spread, rainRaw,
   rainCorrected, drivers, errorMm }.

   Swap `computeDay()` for a fetch() to your FastAPI endpoint
   later; every page reads through the functions at the bottom
   of this file, not the raw arrays, so the UI never needs to
   change when real data replaces this.
   ============================================================ */

/* ---- deterministic PRNG so numbers are stable across pages/reloads ---- */
function mulberry32(seed) {
  return function () {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function seedFromString(str) {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (Math.imul(31, h) + str.charCodeAt(i)) | 0;
  return h;
}

export const LEAD_DAYS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];

export const REGIMES = [
  { id: "active-monsoon", label: "Active Monsoon", color: "#38bdf8" },
  { id: "break-monsoon", label: "Break Monsoon", color: "#f59e0b" },
  { id: "western-disturbance", label: "Western Disturbance", color: "#60a5fa" },
  { id: "cyclonic", label: "Cyclonic Influence", color: "#dc2626" },
  { id: "stable", label: "Stable / Quiescent", color: "#64748b" },
];

export const MODEL_SOURCES = [
  { id: "deterministic", label: "Deterministic (control)" },
  { id: "ensemble-mean", label: "Ensemble Mean (EPS)" },
  { id: "bias-corrected", label: "Bias-Corrected" },
  { id: "blended", label: "Adaptive Blend" },
];

/* Regions mirror the PS79 build doc's July-2019 NOAA slice + the
   India-wide precipitation view from the reference dashboard. */
export const REGIONS = [
  { id: "pune", name: "Pune", state: "Maharashtra", lat: 18.52, lon: 73.86, x: 44, y: 63, weather: "rain", tempC: 23 },
  { id: "mumbai", name: "Mumbai", state: "Maharashtra", lat: 19.07, lon: 72.87, x: 38, y: 60, weather: "storm", tempC: 26 },
  { id: "new-delhi", name: "New Delhi", state: "Delhi", lat: 28.61, lon: 77.20, x: 47, y: 22, weather: "cloudy", tempC: 31 },
  { id: "jaipur", name: "Jaipur", state: "Rajasthan", lat: 26.91, lon: 75.78, x: 40, y: 28, weather: "clear-day", tempC: 34 },
  { id: "ahmedabad", name: "Ahmedabad", state: "Gujarat", lat: 23.02, lon: 72.57, x: 29, y: 41, weather: "cloudy", tempC: 32 },
  { id: "nagpur", name: "Nagpur", state: "Maharashtra", lat: 20.78, lon: 79.05, x: 53, y: 54, weather: "rain", tempC: 27 },
  { id: "hyderabad", name: "Hyderabad", state: "Telangana", lat: 17.38, lon: 78.49, x: 52, y: 66, weather: "cloudy", tempC: 28 },
  { id: "bengaluru", name: "Bengaluru", state: "Karnataka", lat: 12.97, lon: 77.59, x: 50, y: 80, weather: "rain", tempC: 22 },
  { id: "chennai", name: "Chennai", state: "Tamil Nadu", lat: 13.08, lon: 80.27, x: 57, y: 83, weather: "clear-night", tempC: 29 },
  { id: "kolkata", name: "Kolkata", state: "West Bengal", lat: 22.57, lon: 88.36, x: 74, y: 48, weather: "storm", tempC: 30 },
];

/* regime -> weighted pool of plausible day-to-day forecasted conditions */
const REGIME_CONDITION_POOL = {
  "active-monsoon": ["rain", "rain", "storm", "cloudy"],
  "break-monsoon": ["cloudy", "cloudy", "clear-day", "rain"],
  "western-disturbance": ["cloudy", "rain", "cloudy", "storm"],
  cyclonic: ["storm", "storm", "rain", "cloudy"],
  stable: ["clear-day", "clear-night", "cloudy", "clear-day"],
};

/* ---- per-region / per-day synthetic pipeline output ---- */
export function computeDay(regionId, day) {
  const rnd = mulberry32(seedFromString(regionId + "-d" + day));
  const base = 18 + rnd() * 20; // baseline bust risk grows with lead time
  const leadGrowth = day * (2.1 + rnd() * 1.4);
  const noise = (rnd() - 0.5) * 14;
  const bustProbability = Math.max(3, Math.min(97, Math.round(base + leadGrowth + noise)));

  const regimeIdx = Math.floor(rnd() * REGIMES.length);
  const regime = REGIMES[regimeIdx];

  const spread = +(0.6 + rnd() * 3.2 + day * 0.15).toFixed(1); // ensemble spread, mm-equivalent
  const rainRaw = +(2 + rnd() * 48).toFixed(0);
  const correctionFactor = 0.75 + rnd() * 0.4;
  const rainCorrected = +(rainRaw * correctionFactor).toFixed(0);
  const errorMm = +Math.abs(rainRaw - rainCorrected + (rnd() - 0.5) * 30).toFixed(0);
  const categoryGap = Math.round(rnd() * 3);

  const isBust = errorMm > 50 || categoryGap >= 2;
  const label = bustProbability >= 66 ? "Likely Bust" : bustProbability >= 33 ? "Uncertain" : "Reliable";

  /* ---- the actual forecasted weather itself, separate from bust risk ---- */
  const region = getRegion(regionId);
  const pool = REGIME_CONDITION_POOL[regime.id] || ["cloudy"];
  const condition = day === 1 ? region.weather : pool[Math.floor(rnd() * pool.length)];
  const tempHigh = Math.round(region.tempC + (rnd() - 0.4) * 5);
  const tempLow = Math.round(tempHigh - (5 + rnd() * 6));
  const feelsLike = Math.round(tempHigh + (rnd() - 0.5) * 3);
  const humidity = Math.round(55 + rnd() * 40);
  const windKph = Math.round(6 + rnd() * 26);
  const rainChance = Math.round(Math.min(97, Math.max(3, bustProbability * 0.4 + rnd() * 40)));

  const modelWeights = MODEL_SOURCES.map((m) => ({ id: m.id, label: m.label, weight: rnd() }));
  const wsum = modelWeights.reduce((a, b) => a + b.weight, 0);
  modelWeights.forEach((m) => (m.weight = +((m.weight / wsum) * 100).toFixed(0)));

  const driverPool = [
    "high ensemble spread",
    "active monsoon convection",
    "rapid pressure drop",
    "cyclonic circulation nearby",
    "cold cloud-top signature",
    "weak model agreement on track",
    "orographic rainfall enhancement",
    "break-monsoon subsidence",
  ];
  const drivers = [
    driverPool[Math.floor(rnd() * driverPool.length)],
    driverPool[Math.floor(rnd() * driverPool.length)],
  ].filter((v, i, a) => a.indexOf(v) === i);

  return {
    day,
    bustProbability,
    regime,
    spread,
    rainRaw,
    rainCorrected,
    errorMm,
    categoryGap,
    isBust,
    label,
    modelWeights,
    drivers,
    condition,
    tempHigh,
    tempLow,
    feelsLike,
    humidity,
    windKph,
    rainChance,
  };
}

/* ---- today's hour-by-hour forecast timeline (used by the dashboard's
   smooth-scrolling hourly strip). Hour labels use the real current time
   so "Now" always means now; temps/condition are seeded per region so
   they stay stable across reloads. ---- */
export function getHourly(regionId) {
  const region = getRegion(regionId);
  const today = computeDay(regionId, 1);
  const rnd = mulberry32(seedFromString(regionId + "-hourly"));
  const nowHour = new Date().getHours();
  const slots = [0, 3, 6, 9, 12, 15, 18, 21];
  const pool = REGIME_CONDITION_POOL[today.regime.id] || ["cloudy"];

  return slots.map((offset, i) => {
    const hour = (nowHour + offset) % 24;
    const label = offset === 0 ? "Now" : hour === 0 ? "12 AM" : hour === 12 ? "12 PM" : hour > 12 ? `${hour - 12} PM` : `${hour} AM`;
    /* diurnal curve: warmest mid-afternoon, coolest before dawn */
    const diurnal = Math.sin(((hour - 6) / 24) * Math.PI * 2) * 0.5 + 0.5;
    const temp = Math.round(today.tempLow + diurnal * (today.tempHigh - today.tempLow));
    const condition = i === 0 ? today.condition : rnd() < 0.72 ? today.condition : pool[Math.floor(rnd() * pool.length)];
    return { hour, label, temp, condition };
  });
}

export function getRegion(id) {
  return REGIONS.find((r) => r.id === id) || REGIONS[0];
}

export function getForecast(regionId) {
  return LEAD_DAYS.map((d) => computeDay(regionId, d));
}

export function getDay(regionId, day) {
  return computeDay(regionId, day);
}

export function riskTier(prob) {
  if (prob >= 66) return "bad";
  if (prob >= 33) return "warn";
  return "good";
}
export function riskWord(prob) {
  if (prob >= 66) return "Likely Bust";
  if (prob >= 33) return "Uncertain";
  return "Reliable";
}
export function weatherIconFor(weather) {
  const icons = {
    "clear-day": "\u2600\uFE0F",
    "clear-night": "\uD83C\uDF19",
    cloudy: "\u2601\uFE0F",
    rain: "\uD83C\uDF27\uFE0F",
    storm: "\u26C8\uFE0F",
  };
  return icons[weather] || "\u2601\uFE0F";
}
export function weatherLabelFor(weather) {
  const labels = {
    "clear-day": "Clear",
    "clear-night": "Clear",
    cloudy: "Partly Cloudy",
    rain: "Rain Showers",
    storm: "Thunderstorms",
  };
  return labels[weather] || "Cloudy";
}
export function regimeBlurb(id) {
  const map = {
    "active-monsoon": "Strong, organized convection. Rainfall totals tend to run high with moderate model agreement.",
    "break-monsoon": "Monsoon trough shifts north; rainfall subsides but timing of resumption is hard to pin down.",
    "western-disturbance": "Extratropical trough interacting with the Himalayas \u2014 raises spread for northern regions.",
    cyclonic: "A cyclonic circulation is influencing the region, historically the largest driver of forecast busts.",
    stable: "Quiescent synoptic pattern. Forecasts are typically most reliable under this regime.",
  };
  return map[id] || "";
}

/* ---- historical verification (Phase 8 style) ---- */
export function getHistory(regionId) {
  const rnd = mulberry32(seedFromString(regionId + "-hist"));
  const events = [
    { date: "14 Jul 2019", desc: "Heavy-rainfall miss during active monsoon burst", flagged: true },
    { date: "22 Jul 2019", desc: "Forecast held within tolerance despite high spread", flagged: false },
    { date: "29 Jul 2019", desc: "Category gap of 2 during break-monsoon transition", flagged: true },
    { date: "05 Aug 2019", desc: "Cyclonic circulation shifted track late", flagged: true },
    { date: "18 Aug 2019", desc: "Ensemble mean tracked ground truth closely", flagged: false },
  ];
  return {
    rmse: +(6 + rnd() * 5).toFixed(1),
    csi: +(0.45 + rnd() * 0.35).toFixed(2),
    hitRate: Math.round(60 + rnd() * 30),
    falseAlarm: Math.round(8 + rnd() * 20),
    events,
  };
}

export const PAGES = [
  { id: "dashboard", label: "Dashboard" },
  { id: "bust", label: "Bust Detection" },
  { id: "regime", label: "Regime" },
  { id: "ensemble", label: "Ensemble" },
  { id: "history", label: "History" },
];
