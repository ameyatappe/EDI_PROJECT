import React, { useMemo, useState, useEffect } from "react";
import Gauge from "../components/Gauge";
import IndiaMap from "../components/IndiaMap";
import TodayTimeline from "../components/TodayTimeline";
import LeadTimeGraph from "../components/LeadTimeGraph";

import {
  REGIMES,
  getRegion,
  getForecast,
  riskTier,
  regimeBlurb,
  weatherIconFor,
  weatherLabelFor,
} from "../data";

import {
  predictBatch,
  buildPredictionInput,
  getAnalytics,
} from "../api";

/* ============================================================
   Dashboard

   REAL ML FLOW:
   Frontend forecast inputs
        ↓
   FastAPI /api/predict-batch
        ↓
   XGBoost classifier + expected-error regressor
        ↓
   Real bust probability + expected error
        ↓
   Dashboard

   The existing visual/weather/regime data is retained for now.
   Only the model outputs are replaced with backend results.
   ============================================================ */

export default function Dashboard({
  regionId,
  onNavigate,
  onSelectRegion,
}) {
  const [selectedDay, setSelectedDay] = useState(1);

  const [mlForecast, setMlForecast] = useState([]);
  const [mlLoading, setMlLoading] = useState(false);
  const [mlError, setMlError] = useState(null);

  const [analytics, setAnalytics] = useState(null);

  // ---------------------------------------------------------
  // Reset selected day when region changes
  // ---------------------------------------------------------
  useEffect(() => {
    setSelectedDay(1);
  }, [regionId]);

  const region = getRegion(regionId);

  /*
   * Keep the friend's existing forecast layer as the source
   * for forecast/weather/regime inputs.
   */
  const baseForecast = useMemo(
    () => getForecast(regionId),
    [regionId]
  );

  // ---------------------------------------------------------
  // Get REAL XGBoost predictions for all 10 lead days
  // ---------------------------------------------------------
  useEffect(() => {
    let cancelled = false;

    async function loadMLForecast() {
      if (!baseForecast.length) return;

      setMlLoading(true);
      setMlError(null);

      try {
        const points = baseForecast.map((dayData) =>
          buildPredictionInput(
            region,
            dayData,
            dayData.day
          )
        );

        const response = await predictBatch(points);

        if (cancelled) return;

        const results = Array.isArray(response)
          ? response
          : response.results || [];

        /*
         * Match each backend prediction to the corresponding
         * lead day.
         */
        // The current backend prediction response does not include
        // lead_time_days in each result. The results are returned in
        // the same order as the input points, so match by array index.
        const merged = baseForecast.map((dayData, index) => {
          const result = results[index];

          if (!result) {
            return dayData;
          }

          const bustProbability = Math.round(
            Number(result.bust_probability || 0) * 100
          );

          return {
            ...dayData,

            // REAL ML OUTPUT
            bustProbability,

            errorMm: Number(
              result.estimated_error_mm || 0
            ),

            isBust: Boolean(result.is_bust),

            label:
              result.risk_level === "CRITICAL"
                ? "Likely Bust"
                : result.risk_level === "HIGH"
                  ? "Likely Bust"
                  : result.risk_level === "MEDIUM"
                    ? "Uncertain"
                    : "Reliable",

            // Keep backend result available
            mlResult: result,
          };
        });

        setMlForecast(merged);
      } catch (err) {
        if (!cancelled) {
          console.error(
            "Dashboard ML prediction failed:",
            err
          );

          setMlError(err.message);
          setMlForecast([]);
        }
      } finally {
        if (!cancelled) {
          setMlLoading(false);
        }
      }
    }

    loadMLForecast();

    return () => {
      cancelled = true;
    };
  }, [regionId, baseForecast, region]);

  // ---------------------------------------------------------
  // Load database analytics
  // ---------------------------------------------------------
  useEffect(() => {
    let cancelled = false;

    async function loadAnalytics() {
      try {
        const result = await getAnalytics();

        if (!cancelled) {
          setAnalytics(result);
        }
      } catch (err) {
        console.error(
          "Dashboard analytics failed:",
          err
        );
      }
    }

    loadAnalytics();

    return () => {
      cancelled = true;
    };
  }, [regionId, mlForecast.length]);

  /*
   * While ML is loading, retain the existing visual forecast.
   * Once predictions arrive, mlForecast becomes the source.
   */
  const forecast =
    mlForecast.length > 0
      ? mlForecast
      : baseForecast;

  const today = forecast[0];

  const tier = riskTier(
    Number(today?.bustProbability || 0)
  );

  // ---------------------------------------------------------
  // Selected lead day
  // ---------------------------------------------------------
  const currentDay =
    forecast.find(
      (d) => d.day === selectedDay
    ) || forecast[0];

  const currentTier = riskTier(
    Number(currentDay?.bustProbability || 0)
  );

  // ---------------------------------------------------------
  // Dynamic regime display
  //
  // Regime classification is still from the frontend
  // forecast layer. This is NOT being presented as an
  // XGBoost output.
  // ---------------------------------------------------------
  const dayRegimes = useMemo(() => {
    if (!currentDay) return [];

    const primaryId = currentDay.regime.id;

    const items = REGIMES.map((r) => {
      const isPrimary =
        r.id === primaryId;

      const base = isPrimary
        ? 52 + ((currentDay.day * 4) % 15)
        : 7 +
          ((r.id.length * 3 +
            currentDay.day * 2) %
            11);

      return {
        ...r,
        isPrimary,
        raw: base,
      };
    });

    const sum = items.reduce(
      (acc, it) => acc + it.raw,
      0
    );

    return items.map((it) => ({
      ...it,
      pct: Math.round(
        (it.raw / sum) * 100
      ),
    }));
  }, [
    currentDay?.day,
    currentDay?.regime?.id,
  ]);

  if (!today || !currentDay) {
    return (
      <div className="content">
        <div className="panel">
          <div className="panel-body">
            Loading dashboard...
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="content">

      {/* =====================================================
          HERO
          ===================================================== */}
      <div className="hero">
        <div>
          <div className="hero-loc">
            {region.state.toUpperCase()} ·{" "}
            {weatherLabelFor(
              today.condition
            ).toUpperCase()}
          </div>

          <h1 className="hero-name">
            {region.name}
          </h1>

          <div className="hero-score-row">
            <div className="hero-score">
              {weatherIconFor(
                today.condition
              )}{" "}
              {today.tempHigh}
              <sup>°</sup>
            </div>

            <span
              className="hero-badge"
              style={{
                color: `var(--${tier})`,
                borderColor: `var(--${tier})`,
              }}
              title="Forecast-bust risk for today"
            >
              {today.label} forecast
            </span>
          </div>

          <div className="hero-meta">
            H:{today.tempHigh}° L:
            {today.tempLow}° · Feels like{" "}
            {today.feelsLike}° ·{" "}
            {today.rainChance}% chance of rain ·{" "}
            {today.windKph} kph wind
          </div>
        </div>

        <div className="hero-right">
          <div className="hero-note">
            {weatherLabelFor(
              today.condition
            )}{" "}
            expected today under a{" "}
            {today.regime.label.toLowerCase()}{" "}
            regime, with humidity around{" "}
            {today.humidity}%.

            <br />

            {mlLoading
              ? "Calculating live bust probability from the XGBoost model..."
              : "Select any lead day below to analyze the model's bust probability, synoptic regime, and ensemble spread."}
          </div>
        </div>
      </div>

      {/* =====================================================
          ML STATUS
          ===================================================== */}
      {mlError && (
        <div
          className="panel"
          style={{
            marginTop: 14,
            borderColor: "var(--bad)",
          }}
        >
          <div className="panel-body">
            <b>ML prediction error:</b>{" "}
            {mlError}
          </div>
        </div>
      )}

      {mlLoading && (
        <div
          className="panel"
          style={{
            marginTop: 14,
          }}
        >
          <div className="panel-body">
            Running XGBoost predictions for{" "}
            {region.name} — Days 1–10...
          </div>
        </div>
      )}

      {/* =====================================================
          HOURLY TIMELINE
          ===================================================== */}
      <TodayTimeline regionId={regionId} />

      {/* =====================================================
          10-DAY LEAD-TIME GRAPH
          ===================================================== */}
      <LeadTimeGraph
        forecast={forecast}
        selectedDay={selectedDay}
        onSelectDay={setSelectedDay}
      />

      {/* =====================================================
          THREE MAIN CARDS
          ===================================================== */}
      <div className="grid-thirds mt14">

        {/* ---------------------------------------------------
            CARD 1 — REAL XGBOOST BUST DETECTION
            --------------------------------------------------- */}
        <div className="panel mini-card">
          <div
            className="panel-head"
            style={{
              padding: "0 0 8px",
            }}
          >
            <span className="panel-title">
              BUST DETECTION — DAY{" "}
              {currentDay.day}
            </span>

            <button
              className="panel-link"
              onClick={() =>
                onNavigate("bust")
              }
            >
              Open →
            </button>
          </div>

          <div
            className="flex center"
            style={{ gap: 14 }}
          >
            <Gauge
              value={
                currentDay.bustProbability
              }
              size={150}
              condition={
                currentDay.condition
              }
              isSunny={
                region.weather ===
                  "clear-day" ||
                currentDay.condition ===
                  "clear-day"
              }
            />

            <div>
              <div className="big-stat">
                {
                  currentDay.bustProbability
                }
                %
              </div>

              <div className="big-stat-label">
                Day {currentDay.day}{" "}
                XGBoost probability
              </div>

              <span
                className="chip mt8"
                style={{
                  display: "inline-block",
                  color: `var(--${currentTier})`,
                  borderColor: `var(--${currentTier})`,
                  fontSize: 11,
                  padding: "2px 8px",
                  marginTop: 6,
                }}
              >
                {currentDay.label}
              </span>
            </div>
          </div>

          <div
            className="stat-note"
            style={{ marginTop: 10 }}
          >
            <b>Estimated error:</b>{" "}
            {Number(
              currentDay.errorMm || 0
            ).toFixed(1)}{" "}
            mm
          </div>

          <div
            className="stat-note"
            style={{ marginTop: 4 }}
          >
            <b>Model:</b> XGBoost classifier
            + expected-error regressor
          </div>
        </div>

        {/* ---------------------------------------------------
            CARD 2 — REGIME
            --------------------------------------------------- */}
        <div className="panel mini-card">
          <div
            className="panel-head"
            style={{
              padding: "0 0 8px",
            }}
          >
            <span className="panel-title">
              REGIME AWARE — DAY{" "}
              {currentDay.day}
            </span>

            <button
              className="panel-link"
              onClick={() =>
                onNavigate("regime")
              }
            >
              Open →
            </button>
          </div>

          <div
            className="chip"
            style={{
              marginBottom: 8,
              background: `${currentDay.regime.color}22`,
              color:
                currentDay.regime.color,
              borderColor:
                currentDay.regime.color,
              fontWeight: 700,
            }}
          >
            {currentDay.regime.label}
          </div>

          <div
            className="stat-note"
            style={{
              margin: "0 0 10px",
              minHeight: 34,
              lineHeight: 1.45,
            }}
          >
            {regimeBlurb(
              currentDay.regime.id
            )}
          </div>

          {dayRegimes.map((r) => (
            <div
              className="bar-row"
              style={{
                padding: "4px 0",
              }}
              key={r.id}
            >
              <div
                className="br-label"
                style={{
                  width: 120,
                  fontSize: 11.5,
                  fontWeight:
                    r.isPrimary
                      ? 700
                      : 400,
                  color: r.isPrimary
                    ? r.color
                    : "inherit",
                }}
              >
                {r.label}
              </div>

              <div className="br-track">
                <div
                  className="br-fill"
                  style={{
                    width: `${r.pct}%`,
                    background: r.color,
                  }}
                />
              </div>

              <div
                className="br-val"
                style={{
                  fontWeight:
                    r.isPrimary
                      ? 700
                      : 500,
                  color: r.isPrimary
                    ? r.color
                    : "inherit",
                }}
              >
                {r.pct}%
              </div>
            </div>
          ))}
        </div>

        {/* ---------------------------------------------------
            CARD 3 — ENSEMBLE
            --------------------------------------------------- */}
        <div className="panel mini-card">
          <div
            className="panel-head"
            style={{
              padding: "0 0 8px",
            }}
          >
            <span className="panel-title">
              ENSEMBLE SPREAD — DAY{" "}
              {currentDay.day}
            </span>

            <button
              className="panel-link"
              onClick={() =>
                onNavigate("ensemble")
              }
            >
              Open →
            </button>
          </div>

          <div
            className="flex between center"
            style={{ marginBottom: 8 }}
          >
            <span
              className="stat-note"
              style={{ margin: 0 }}
            >
              Blended rain:{" "}
              <b>
                {currentDay.rainCorrected}{" "}
                mm
              </b>
            </span>

            <span
              className="chip chip-info"
              style={{
                fontSize: 11,
                padding: "2px 8px",
              }}
            >
              Spread ±
              {currentDay.spread} mm
            </span>
          </div>

          {currentDay.modelWeights?.map(
            (m) => (
              <div
                className="bar-row"
                style={{
                  padding: "4px 0",
                }}
                key={m.id}
              >
                <div
                  className="br-label"
                  style={{
                    width: 120,
                    fontSize: 11.5,
                  }}
                >
                  {m.label}
                </div>

                <div className="br-track">
                  <div
                    className="br-fill"
                    style={{
                      width: `${m.weight}%`,
                      background:
                        "var(--info)",
                    }}
                  />
                </div>

                <div className="br-val">
                  {m.weight}%
                </div>
              </div>
            )
          )}
        </div>
      </div>

      {/* =====================================================
          INDIA MAP + REAL DATABASE SUMMARY
          ===================================================== */}
      <div className="grid mt14">

        {/* ---------------------------------------------------
            INDIA MAP
            --------------------------------------------------- */}
        <div className="panel">
          <div className="panel-head">
            <span className="panel-title">
              <svg
                viewBox="0 0 24 24"
                fill="none"
              >
                <path
                  d="M9 20l-6-3V4l6 3m0 13l6-3m-6 3V7m6 10l6 3V6l-6-3m0 14V4"
                  stroke="#8ea0b8"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
              </svg>

              INDIA — SELECTED LOCATION
              (DAY {currentDay.day})
            </span>
          </div>

          <div className="panel-body">
            <IndiaMap
              selectedId={regionId}
              onSelect={onSelectRegion}
              day={currentDay.day}
            />

            <div className="map-legend">
              <b>
                <span className="risk-dot risk-good" />
                Reliable &lt;33%
              </b>

              <b>
                <span className="risk-dot risk-warn" />
                Uncertain 33–65%
              </b>

              <b>
                <span className="risk-dot risk-bad" />
                Likely bust ≥66%
              </b>
            </div>
          </div>
        </div>

        {/* ---------------------------------------------------
            REAL DATABASE SUMMARY
            --------------------------------------------------- */}
        <div className="panel">
          <div className="panel-head">
            <span className="panel-title">
              PREDICTION SUMMARY
            </span>

            <button
              className="panel-link"
              onClick={() =>
                onNavigate("history")
              }
            >
              History →
            </button>
          </div>

          <div className="panel-body">
            <div
              className="flex between"
              style={{
                gap: 10,
                marginBottom: 14,
              }}
            >
              <div>
                <div
                  className="big-stat"
                  style={{
                    fontSize: 26,
                  }}
                >
                  {analytics
                    ? analytics.bust_rate.toFixed(
                        2
                      ) + "%"
                    : "—"}
                </div>

                <div className="big-stat-label">
                  Bust rate
                </div>
              </div>

              <div>
                <div
                  className="big-stat"
                  style={{
                    fontSize: 26,
                  }}
                >
                  {analytics
                    ? Number(
                        analytics.average_expected_error_mm
                      ).toFixed(1)
                    : "—"}
                </div>

                <div className="big-stat-label">
                  Avg error (mm)
                </div>
              </div>

              <div>
                <div
                  className="big-stat"
                  style={{
                    fontSize: 26,
                  }}
                >
                  {analytics
                    ? analytics.total_predictions
                    : "—"}
                </div>

                <div className="big-stat-label">
                  Predictions
                </div>
              </div>
            </div>

            <div
              className="panel-title"
              style={{
                fontSize: 11,
                marginBottom: 8,
                color: "var(--muted)",
              }}
            >
              CURRENT MODEL OUTPUT
            </div>

            <div
              className="list-row"
              style={{
                padding: "8px 0",
              }}
            >
              <span
                className="lr-dot"
                style={{
                  color:
                    currentDay.bustProbability >=
                    66
                      ? "var(--bad)"
                      : currentDay.bustProbability >=
                          33
                        ? "var(--warn)"
                        : "var(--good)",
                }}
              />

              <div
                style={{
                  flex: 1,
                  minWidth: 0,
                }}
              >
                <div className="lr-title">
                  Day {currentDay.day} ·{" "}
                  {
                    currentDay.bustProbability
                  }
                  % bust probability
                </div>

                <div className="lr-sub">
                  Expected error:{" "}
                  {Number(
                    currentDay.errorMm || 0
                  ).toFixed(1)}{" "}
                  mm ·{" "}
                  {currentDay.isBust
                    ? "Bust detected"
                    : "Within expected range"}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* =====================================================
          FOOTNOTE
          ===================================================== */}
      <div className="foot-note">
        Bust probability and expected forecast error
        are generated by the trained XGBoost models
        through the FastAPI backend. Weather and regime
        presentation data will be replaced with the
        production forecast pipeline in the next
        integration stage.
      </div>
    </div>
  );
}