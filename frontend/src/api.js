const base = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function request(path, { signal, ...params } = {}) {
  const query = new URLSearchParams(
    Object.entries(params).filter(([, value]) => value !== "" && value != null),
  );
  const timeout = AbortSignal.timeout(18000);
  let response;
  try {
    response = await fetch(`${base}/api/${path}${query.size ? `?${query}` : ""}`, {
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: { Accept: "application/json" },
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new Error(timeout.aborted ? "The forecast request timed out." : "Could not reach the forecast backend.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(data?.detail?.message ||
      (Array.isArray(data?.detail) ? data.detail.map(({ msg }) => msg).join(" ") : "") ||
      `The forecast backend returned HTTP ${response.status}.`);
  }
  return data;
}

function requirePrediction(row) {
  if (!row?.forecast_init_utc || !Number.isFinite(row?.bust_probability) ||
      row.bust_probability < 0 || row.bust_probability > 1 ||
      !Number.isFinite(row.forecast_rainfall_mm) || !Number.isFinite(row.probability_threshold) ||
      typeof row.is_bust !== "boolean" ||
      !["BUST_FLAGGED", "BELOW_THRESHOLD"].includes(row.risk_level)) {
    throw new Error("The backend returned an incomplete prediction.");
  }
}

function readPredictions(data) {
  data.results.forEach(requirePrediction);
  return data;
}

export const api = {
  health: (signal) => request("health", { signal }),
  model: (signal) => request("model-info", { signal }),
  dashboard: (lead, signal) => request("dashboard", { lead_day: lead, signal }).then(readPredictions),
  map: (lead, signal) => request("bust-map", { lead_day: lead, signal }).then((data) => {
    data.features.forEach(({ properties }) => requirePrediction(properties));
    return data;
  }),
  forecast: (city, signal) => request(`forecast/${encodeURIComponent(city)}`, { signal }).then(readPredictions),
  explain: (city, init, lead, mode, signal) =>
    request(`explain/${encodeURIComponent(city)}`, { init, lead_day: lead, mode, signal }).then((data) => {
      requirePrediction(data.prediction);
      return data;
    }),
  history: (city, init, lead, signal) => request("history", { city, init, lead_day: lead, signal }).then(readPredictions),
  benchmarks: (signal) => request("benchmarks", { signal }),
};
