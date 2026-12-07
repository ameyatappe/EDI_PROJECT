import React, { useEffect, useMemo, useState } from "react";

import {
  REGIMES,
  getRegion,
  getForecast,
  regimeBlurb,
  riskTier,
} from "../data";

import {
  predictBatch,
  buildPredictionInput,
} from "../api";


/* ============================================================
   Weather Regime page

   Regime classification remains the meteorological context layer.
   Bust probability + expected error are supplied by the live
   XGBoost backend.

   Flow:
   Frontend forecast inputs
        ↓
   FastAPI /api/predict-batch
        ↓
   XGBoost classifier + regressor
        ↓
   Live bust probability / expected error
   ============================================================ */

export default function Regime({ regionId }) {

  const region = getRegion(regionId);

  const forecast = useMemo(
    () => getForecast(regionId),
    [regionId]
  );

  const today = forecast[0];

  const [predictions, setPredictions] = useState([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");


  /* ----------------------------------------------------------
     Load live XGBoost predictions
     ---------------------------------------------------------- */

  useEffect(() => {

    let cancelled = false;

    async function loadPredictions() {

      setLoading(true);
      setError("");

      try {

        const points = forecast.map((dayData) =>
          buildPredictionInput(
            region,
            dayData,
            dayData.day
          )
        );

        const response = await predictBatch(points);

        if (!cancelled) {

          setPredictions(
            response.results || []
          );

        }

      } catch (err) {

        console.error(
          "Regime XGBoost prediction failed:",
          err
        );

        if (!cancelled) {

          setError(
            err.message ||
            "Unable to load live XGBoost predictions."
          );

          setPredictions([]);

        }

      } finally {

        if (!cancelled) {
          setLoading(false);
        }

      }

    }

    loadPredictions();

    return () => {
      cancelled = true;
    };

  }, [regionId, region, forecast]);


  /* ----------------------------------------------------------
     Match backend result with each lead day by array index.
     predict-batch returns results in the same order as points.
     ---------------------------------------------------------- */

  const liveForecast = useMemo(() => {

    return forecast.map((dayData, index) => {

      const prediction =
        predictions[index];

      if (!prediction) {

        return {
          ...dayData,
          liveBustProbability:
            dayData.bustProbability,

          liveExpectedError:
            dayData.errorMm,
        };

      }

      return {
        ...dayData,

        liveBustProbability:
          Math.round(
            Number(
              prediction.bust_probability || 0
            ) * 100
          ),

        liveExpectedError:
          Number(
            prediction.estimated_error_mm || 0
          ),

        liveRiskLevel:
          prediction.risk_level,

        liveIsBust:
          prediction.is_bust,
      };

    });

  }, [forecast, predictions]);


  const liveToday =
    liveForecast[0] || today;


  /* ----------------------------------------------------------
     Regime counts
     ---------------------------------------------------------- */

  const counts = {};

  liveForecast.forEach((d) => {

    counts[d.regime.id] =
      (counts[d.regime.id] || 0) + 1;

  });


  const todayBustProbability =
    Number(
      liveToday.liveBustProbability ?? 0
    );


  const todayExpectedError =
    Number(
      liveToday.liveExpectedError ?? 0
    );


  const todayRisk =
    riskTier(todayBustProbability);


  return (

    <div className="content">

      {/* ======================================================
          HEADER
          ====================================================== */}

      <div className="hero">

        <div>

          <div className="hero-loc">
            WEATHER REGIME
          </div>

          <h1 className="hero-name">
            {region.name}
          </h1>

          <div className="hero-meta">
            Prevailing weather regime is classified
            first, then forecast reliability is evaluated
            using the live XGBoost model.
          </div>

        </div>

      </div>


      {/* ======================================================
          LIVE MODEL STATUS
          ====================================================== */}

      <div
        className="panel"
        style={{
          marginBottom: 14,
        }}
      >

        <div className="panel-head">

          <span className="panel-title">
            XGBOOST RELIABILITY STATUS
          </span>

          <span
            className={
              `chip ${
                loading
                  ? "chip-violet"
                  : error
                    ? "chip-red"
                    : "chip-green"
              }`
            }
          >
            {loading
              ? "Loading"
              : error
                ? "Unavailable"
                : "Live Model"
            }
          </span>

        </div>

        <div className="panel-body">

          {loading && (

            <div className="stat-note">

              Loading live XGBoost predictions
              for the 10-day regime window...

            </div>

          )}

          {!loading && error && (

            <div className="stat-note">

              {error}

            </div>

          )}

          {!loading && !error && (

            <div className="grid">

              <div>

                <div className="big-stat">
                  {todayBustProbability}%
                </div>

                <div className="big-stat-label">
                  Day 1 bust probability
                </div>

              </div>


              <div>

                <div className="big-stat">
                  {todayExpectedError.toFixed(1)} mm
                </div>

                <div className="big-stat-label">
                  Expected forecast error
                </div>

              </div>


              <div>

                <div className="big-stat">
                  {todayRisk.toUpperCase()}
                </div>

                <div className="big-stat-label">
                  Current reliability level
                </div>

              </div>

            </div>

          )}

        </div>

      </div>


      {/* ======================================================
          REGIME TIMELINE
          ====================================================== */}

      <div className="panel">

        <div className="panel-head">

          <span className="panel-title">
            REGIME TIMELINE — DAY 1 TO 10
          </span>

        </div>

        <div className="panel-body">

          <div
            className="flex"
            style={{
              gap: 3,
              height: 34,
              borderRadius: 8,
              overflow: "hidden",
            }}
          >

            {liveForecast.map((d) => (

              <div
                key={d.day}
                style={{
                  flex: 1,
                  background: d.regime.color,
                }}
                title={
                  `Day ${d.day} · ${d.regime.label}` +
                  ` · XGBoost bust risk: ` +
                  `${d.liveBustProbability}%`
                }
              />

            ))}

          </div>


          <div className="flex between mt8 small muted">

            {liveForecast.map((d) => (

              <span key={d.day}>
                D{d.day}
              </span>

            ))}

          </div>

        </div>

      </div>


      {/* ======================================================
          REGIME TYPES
          ====================================================== */}

      <div className="grid-thirds mt14">

        {REGIMES.map((r) => {

          const active =
            r.id === today.regime.id;

          return (

            <div
              className="panel mini-card"
              key={r.id}
              style={{
                borderColor:
                  active
                    ? r.color
                    : "var(--line)",

                boxShadow:
                  active
                    ? `0 0 0 1px ${r.color} inset`
                    : "none",
              }}
            >

              <div className="flex between center">

                <div className="panel-title">
                  {r.label}
                </div>

                {active && (

                  <span className="chip chip-violet">
                    Current
                  </span>

                )}

              </div>


              <div className="stat-note">

                {regimeBlurb(r.id)}

              </div>

            </div>

          );

        })}

      </div>


      {/* ======================================================
          10-DAY REGIME MIX
          ====================================================== */}

      <div className="grid mt14">

        <div className="panel">

          <div className="panel-head">

            <span className="panel-title">
              10-DAY REGIME MIX
            </span>

          </div>

          <div className="panel-body">

            {REGIMES.map((r) => {

              const count =
                counts[r.id] || 0;

              const pct =
                Math.round(
                  (count / liveForecast.length) * 100
                );

              return (

                <div
                  className="bar-row"
                  key={r.id}
                >

                  <div className="br-label">
                    {r.label}
                  </div>

                  <div className="br-track">

                    <div
                      className="br-fill"
                      style={{
                        width: `${pct}%`,
                        background: r.color,
                      }}
                    />

                  </div>

                  <div className="br-val">
                    {count}/10
                  </div>

                </div>

              );

            })}

          </div>

        </div>


        {/* ====================================================
            CURRENT DAY DETAIL
            ==================================================== */}

        <div className="panel">

          <div className="panel-head">

            <span className="panel-title">
              CURRENT DAY DETAIL
            </span>

          </div>

          <div className="panel-body">

            <div
              className="chip chip-violet"
              style={{
                marginBottom: 10,
              }}
            >
              {today.regime.label}
            </div>


            <div
              className="stat-note"
              style={{
                marginTop: 0,
              }}
            >
              {regimeBlurb(
                today.regime.id
              )}
            </div>


            {/* Ensemble spread */}

            <div className="bar-row">

              <div className="br-label">
                Ensemble spread
              </div>

              <div className="br-track">

                <div
                  className="br-fill"
                  style={{
                    width: `${Math.min(
                      100,
                      Number(
                        today.spread || 0
                      ) * 14
                    )}%`,
                    background:
                      "var(--info)",
                  }}
                />

              </div>

              <div className="br-val">
                {today.spread} mm
              </div>

            </div>


            {/* LIVE XGBoost bust probability */}

            <div className="bar-row">

              <div className="br-label">
                XGBoost bust probability
              </div>

              <div className="br-track">

                <div
                  className="br-fill"
                  style={{
                    width:
                      `${todayBustProbability}%`,

                    background:
                      `var(--${todayRisk})`,
                  }}
                />

              </div>

              <div className="br-val">

                {todayBustProbability}%

              </div>

            </div>


            {/* LIVE expected error */}

            <div className="bar-row">

              <div className="br-label">
                Expected forecast error
              </div>

              <div className="br-track">

                <div
                  className="br-fill"
                  style={{
                    width: `${Math.min(
                      100,
                      todayExpectedError * 2
                    )}%`,
                    background:
                      "var(--info)",
                  }}
                />

              </div>

              <div className="br-val">

                {todayExpectedError.toFixed(1)} mm

              </div>

            </div>

          </div>

        </div>

      </div>


      {/* ======================================================
          DAY-BY-DAY LIVE RISK
          ====================================================== */}

      <div className="panel mt14">

        <div className="panel-head">

          <span className="panel-title">
            XGBOOST RISK BY LEAD DAY
          </span>

        </div>

        <div className="panel-body">

          {liveForecast.map((d) => {

            const probability =
              Number(
                d.liveBustProbability || 0
              );

            const tier =
              riskTier(probability);

            return (

              <div
                className="bar-row"
                key={d.day}
              >

                <div
                  className="br-label"
                  style={{
                    minWidth: 48,
                  }}
                >
                  Day {d.day}
                </div>


                <div className="br-track">

                  <div
                    className="br-fill"
                    style={{
                      width:
                        `${probability}%`,

                      background:
                        `var(--${tier})`,
                    }}
                  />

                </div>


                <div className="br-val">

                  {probability}%

                </div>

              </div>

            );

          })}

        </div>

      </div>

    </div>

  );

}