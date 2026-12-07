import React, { useEffect, useState } from "react";
import Gauge from "../components/Gauge";
import {
  LEAD_DAYS,
  getRegion,
  getDay,
  riskTier,
} from "../data";
import {
  predictWeather,
  buildPredictionInput,
} from "../api";

/* ============================================================
   Bust Detection page

   REAL ML INTEGRATION:
   - Uses the existing frontend forecast data as model inputs
   - Sends the 8 required features to FastAPI
   - Receives bust probability from XGBoost classifier
   - Receives expected error from XGBoost regressor
   - Displays the real backend result in the existing UI

   The score breakdown remains a UI interpretation of the
   available input/output values and is NOT presented as
   additional model output.
   ============================================================ */

export default function BustDetection({ regionId }) {
  const [day, setDay] = useState(1);
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  /* Reset to Day 1 whenever the monitored location changes */
  useEffect(() => {
    setDay(1);
  }, [regionId]);

  const region = getRegion(regionId);
  const demoDay = getDay(regionId, day);

  /* ==========================================================
     REAL XGBOOST PREDICTION
     ========================================================== */
  useEffect(() => {
    let cancelled = false;

    async function loadPrediction() {
      setLoading(true);
      setError(null);

      // Prevent displaying the previous day's result while
      // the new day's prediction is being calculated.
      setPrediction(null);

      try {
        const input = buildPredictionInput(
          region,
          demoDay,
          day
        );

        console.log(
          `Running XGBoost prediction: ${region.name}, Day ${day}`,
          input
        );

        const result = await predictWeather(input);

        if (!cancelled) {
          setPrediction(result);

          console.log(
            `XGBoost result: ${region.name}, Day ${day}`,
            result
          );
        }
      } catch (err) {
        if (!cancelled) {
          console.error("Prediction failed:", err);
          setError(err.message || "Prediction request failed");
          setPrediction(null);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadPrediction();

    return () => {
      cancelled = true;
    };
  }, [regionId, day]);

  /* ==========================================================
     REAL MODEL OUTPUT
     ========================================================== */

  const bustProbability = prediction
    ? Math.round(
        Number(prediction.bust_probability || 0) * 100
      )
    : 0;

  const estimatedError = prediction
    ? Number(prediction.estimated_error_mm || 0).toFixed(1)
    : "—";

  const isBust = prediction?.is_bust ?? false;

  const riskLevel = prediction?.risk_level || "NORMAL";

  const tier = riskTier(bustProbability);

  /* ==========================================================
     SCORE BREAKDOWN

     These are visual indicators based on the current input
     and real ML probability. They are NOT direct XGBoost
     feature-importance values.
     ========================================================== */

  const spreadScore = Math.min(
    100,
    Math.round(Number(demoDay.spread || 0) * 14)
  );

  const regimeScore = Math.min(
    100,
    Math.round(
      bustProbability * 0.6 +
        (
          demoDay.regime.id === "cyclonic" ||
          demoDay.regime.id === "break-monsoon"
            ? 18
            : 0
        )
    )
  );

  const historyScore = Math.min(
    100,
    Math.round(
      bustProbability * 0.8 +
        (day > 6 ? 10 : 0)
    )
  );

  const rows = [
    {
      label: "Ensemble spread",
      val: spreadScore,
      color: "var(--info)",
    },
    {
      label: "Regime instability",
      val: regimeScore,
      color: "var(--violet)",
    },
    {
      label: "Historical error at this lead time",
      val: historyScore,
      color: "var(--warn)",
    },
  ];

  return (
    <div className="content">

      {/* ======================================================
          HEADER
          ====================================================== */}

      <div className="hero">
        <div>
          <div className="hero-loc">
            BUST DETECTION
          </div>

          <h1 className="hero-name">
            {region.name} · Day {day}
          </h1>

          <div className="hero-meta">
            Forecast-bust probability from the XGBoost classifier
          </div>
        </div>

        {/* Lead-time selector */}
        <div className="tab-row">
          {LEAD_DAYS.map((dd) => (
            <button
              key={dd}
              className={dd === day ? "active" : ""}
              onClick={() => setDay(dd)}
            >
              Day {dd}
            </button>
          ))}
        </div>
      </div>

      {/* ======================================================
          LOADING
          ====================================================== */}

      {loading && (
        <div
          className="panel"
          style={{ marginBottom: 14 }}
        >
          <div className="panel-body">
            Running XGBoost prediction for{" "}
            {region.name}, Day {day}...
          </div>
        </div>
      )}

      {/* ======================================================
          ERROR
          ====================================================== */}

      {error && (
        <div
          className="panel"
          style={{
            marginBottom: 14,
            borderColor: "var(--bad)",
          }}
        >
          <div className="panel-body">
            <b>Prediction error:</b> {error}
          </div>
        </div>
      )}

      {/* ======================================================
          MAIN GRID
          ====================================================== */}

      <div className="grid">

        {/* ====================================================
            LEFT — BUST PROBABILITY
            ==================================================== */}

        <div className="panel">
          <div className="panel-head">

            <span className="panel-title">
              BUST PROBABILITY — GAUGE SWEEP
            </span>

            <span className={`chip chip-${tier}`}>
              {loading
                ? "CALCULATING"
                : prediction
                  ? riskLevel
                  : "WAITING"}
            </span>

          </div>

          <div
            className="panel-body flex"
            style={{
              flexDirection: "column",
              alignItems: "center",
              paddingTop: 6,
            }}
          >

            {/* REAL ML PROBABILITY */}
            <Gauge
              value={bustProbability}
              size={300}
              showReadout
              condition={demoDay.condition}
              isSunny={
                region.weather === "clear-day" ||
                demoDay.condition === "clear-day"
              }
            />

            <div className="gauge-caption">
              {region.name} · {demoDay.regime.label} · lead time Day {day}
            </div>

            {/* SCORE BREAKDOWN */}
            <div
              className="w100 mt14"
              style={{ maxWidth: 520 }}
            >

              <div
                className="panel-title mt14"
                style={{ marginBottom: 6 }}
              >
                SCORE BREAKDOWN
              </div>

              {rows.map((r) => (
                <div
                  className="bar-row"
                  key={r.label}
                >

                  <div className="br-label">
                    {r.label}
                  </div>

                  <div className="br-track">
                    <div
                      className="br-fill"
                      style={{
                        width: `${r.val}%`,
                        background: r.color,
                      }}
                    />
                  </div>

                  <div className="br-val">
                    {r.val}
                  </div>

                </div>
              ))}

            </div>

          </div>
        </div>

        {/* ====================================================
            RIGHT — EXPLAINABILITY
            ==================================================== */}

        <div className="panel">

          <div className="panel-head">
            <span className="panel-title">
              EXPLAINABILITY
            </span>
          </div>

          <div className="panel-body">

            {/* REAL MODEL SUMMARY */}
            <div
              className="hero-note w100"
              style={{ maxWidth: "none" }}
            >
              {prediction ? (
                <>
                  <b>
                    {bustProbability}% bust probability
                  </b>{" "}
                  for {region.name} on Day {day}. The model
                  estimates an expected forecast error of{" "}
                  <b>{estimatedError} mm</b>.
                </>
              ) : loading ? (
                "Running the XGBoost model..."
              ) : (
                "Waiting for the XGBoost prediction..."
              )}
            </div>

            {/* MODEL RESULT */}
            <div
              className="panel-title mt14"
              style={{ marginBottom: 6 }}
            >
              MODEL RESULT
            </div>

            <div
              className="flex between mt8"
              style={{ gap: 10 }}
            >

              {/* Expected error */}
              <div
                className="mini-card panel"
                style={{
                  flex: 1,
                  padding: 12,
                }}
              >

                <div
                  className="big-stat"
                  style={{ fontSize: 22 }}
                >
                  {estimatedError}
                </div>

                <div className="big-stat-label">
                  Estimated error (mm)
                </div>

              </div>

              {/* Classification */}
              <div
                className="mini-card panel"
                style={{
                  flex: 1,
                  padding: 12,
                }}
              >

                <div
                  className="big-stat"
                  style={{ fontSize: 22 }}
                >
                  {prediction
                    ? isBust
                      ? "BUST"
                      : "OK"
                    : "—"}
                </div>

                <div className="big-stat-label">
                  Model classification
                </div>

              </div>

            </div>

            {/* RAINFALL INPUT */}
            <div
              className="panel-title mt14"
              style={{ marginBottom: 6 }}
            >
              RAINFALL — INPUT DATA
            </div>

            <div
              className="flex between"
              style={{ gap: 10 }}
            >

              {/* Forecast rainfall */}
              <div
                className="mini-card panel"
                style={{
                  flex: 1,
                  padding: 12,
                }}
              >

                <div
                  className="big-stat"
                  style={{ fontSize: 22 }}
                >
                  {demoDay.rainRaw} mm
                </div>

                <div className="big-stat-label">
                  Forecast rainfall
                </div>

              </div>

              {/* Ensemble spread */}
              <div
                className="mini-card panel"
                style={{
                  flex: 1,
                  padding: 12,
                }}
              >

                <div
                  className="big-stat"
                  style={{ fontSize: 22 }}
                >
                  {demoDay.spread} mm
                </div>

                <div className="big-stat-label">
                  Ensemble spread
                </div>

              </div>

            </div>

          </div>
        </div>

      </div>

      {/* ======================================================
          FOOTER
          ====================================================== */}

      <div className="foot-note">
        Prediction is served by the trained XGBoost classifier
        and expected-error regressor through the FastAPI backend.
      </div>

    </div>
  );
}