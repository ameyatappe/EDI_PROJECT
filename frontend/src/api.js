const base = (import.meta.env?.VITE_API_BASE_URL || "").replace(/\/$/, "");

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

async function health(signal) {
  if (!base) return request("health", { signal });

  // Render can return an HTML wake-up page before the API process is listening.
  const deadline = AbortSignal.timeout(90000);
  const warmup = signal ? AbortSignal.any([signal, deadline]) : deadline;
  while (!warmup.aborted) {
    try {
      return await request("health", { signal: warmup });
    } catch (error) {
      if (signal?.aborted) throw error;
      if (warmup.aborted) break;
      await new Promise((resolve) => setTimeout(resolve, 3000));
    }
  }
  throw new Error("The forecast backend is waking up or unavailable. Try again in a moment.");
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

function readPredictions(data, validate = requirePrediction) {
  if (!Array.isArray(data?.results)) throw new Error("The backend returned an incomplete forecast list.");
  data.results.forEach(validate);
  return data;
}

export const api = {
  health,
  model: (signal) => request("model-info", { signal }),
  async resolveCycle(mode, init, signal) {
    const data = readPredictions(await request("dashboard", { mode, init, lead_day: 1, signal }));
    if (data.results.length !== 5) throw new Error("The cycle did not return all five cities.");
    const cycle = { mode, init: data.results[0].forecast_init_utc.slice(0, 10) };
    if (init && init !== cycle.init) throw new Error("The requested forecast cycle is unavailable.");
    data.results.forEach((row) => assertCycle(row, cycle));
    if (data.results[0].data_origin?.freshness === "older_cycle") cycle.olderCycle = true;
    return cycle;
  },
  history: (city, init, lead, signal) => request("history", { city, init, lead_day: lead, signal }).then(readPredictions),
  benchmarks: (signal) => request("benchmarks", { signal }),
};

function assertCycle(row, { init, mode }) {
  requirePrediction(row);
  const expectedOrigin = mode === "replay" ? "historical_replay" : "current";
  if (Date.parse(row.forecast_init_utc) !== Date.parse(`${init}T00:00:00Z`) ||
      row.data_origin?.mode !== expectedOrigin) {
    throw new Error("The backend returned a different forecast cycle. Refresh the selection and try again.");
  }
}

export function forCycle(cycle) {
  const query = { init: cycle.init, mode: cycle.mode };
  const read = (row, city, lead) => {
    assertCycle(row, cycle);
    if ((city && row.city !== city) || (lead && row.lead_day !== lead)) {
      throw new Error("The backend returned a different forecast selection.");
    }
    // Explicit follow-up requests may hit a recent cache entry for an older initialization.
    if (cycle.olderCycle) {
      row.data_origin = { ...row.data_origin, delivery: "cache_fallback", freshness: "older_cycle" };
    }
  };
  return {
    async dashboard(lead, signal) {
      const data = await request("dashboard", { ...query, lead_day: lead, signal });
      return readPredictions(data, (row) => read(row, null, lead));
    },
    async map(lead, signal) {
      const data = await request("bust-map", { ...query, lead_day: lead, signal });
      if (!Array.isArray(data?.features)) throw new Error("The backend returned an incomplete risk map.");
      data.features.forEach(({ properties }) => read(properties, null, lead));
      if (cycle.olderCycle && data.features.length) data.data_origin = data.features[0].properties.data_origin;
      return data;
    },
    async forecast(city, signal) {
      const data = await request(`forecast/${encodeURIComponent(city)}`, { ...query, signal });
      readPredictions(data, (row) => read(row, city));
      if (data.results.length !== 7 || data.results.some((row, index) => row.lead_day !== index + 1)) {
        throw new Error("The selected city forecast did not include all seven leads.");
      }
      return data;
    },
    async explain(city, lead, signal) {
      const data = await request(`explain/${encodeURIComponent(city)}`, { ...query, lead_day: lead, signal });
      read(data.prediction, city, lead);
      return data;
    },
  };
}
