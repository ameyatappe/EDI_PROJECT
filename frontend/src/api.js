const API_BASE_URL = "http://127.0.0.1:8000";

// ---------------------------------------------------------
// Backend health
// ---------------------------------------------------------
export async function checkHealth() {
  const response = await fetch(`${API_BASE_URL}/api/health`);

  if (!response.ok) {
    throw new Error("Backend health check failed");
  }

  return response.json();
}

// ---------------------------------------------------------
// Single XGBoost prediction
// ---------------------------------------------------------
export async function predictWeather(data) {
  const response = await fetch(`${API_BASE_URL}/api/predict`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Prediction request failed");
  }

  return response.json();
}

// ---------------------------------------------------------
// Batch XGBoost prediction
// ---------------------------------------------------------
export async function predictBatch(points) {
  const response = await fetch(`${API_BASE_URL}/api/predict-batch`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ points }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Batch prediction request failed");
  }

  return response.json();
}

// ---------------------------------------------------------
// History
// ---------------------------------------------------------
export async function getHistory(limit = 100) {
  const response = await fetch(
    `${API_BASE_URL}/api/history?limit=${limit}`
  );

  if (!response.ok) {
    throw new Error("Failed to fetch prediction history");
  }

  return response.json();
}

// ---------------------------------------------------------
// Analytics
// ---------------------------------------------------------
export async function getAnalytics() {
  const response = await fetch(
    `${API_BASE_URL}/api/analytics/summary`
  );

  if (!response.ok) {
    throw new Error("Failed to fetch analytics");
  }

  return response.json();
}

// ---------------------------------------------------------
// Convert the existing frontend forecast object into the
// 8-feature format expected by the trained XGBoost model.
//
// NOTE:
// The friend's frontend currently contains demo forecast
// values. These are being used as the input layer for now.
// Later we can replace this adapter with real forecast data
// without changing the UI.
// ---------------------------------------------------------
export function buildPredictionInput(region, dayData, day) {
  return {
    latitude: Number(region.lat),
    longitude: Number(region.lon),

    lead_time_days: Number(day),

    forecast_rain: Number(dayData.rainRaw || 0),

    ensemble_spread: Number(dayData.spread || 0),

    pressure_zscore: 0,

    wind_speed_10m: Number(dayData.windKph || 0) / 3.6,

    spatial_pressure_anomaly: 0,

    rain_3day_accum: Number(dayData.rainRaw || 0),

    error_growth_index: Number(dayData.spread || 0),
  };
}

// ---------------------------------------------------------
// Get real ML risk for monitored locations
// ---------------------------------------------------------
export async function getLocationRisks(points) {
  const response = await fetch(
    `${API_BASE_URL}/api/predict-batch`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ points }),
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));

    throw new Error(
      error.detail || "Location risk request failed"
    );
  }

  return response.json();
}