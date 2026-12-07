import React, { useEffect, useMemo, useState } from "react";

import {
  LEAD_DAYS,
  getRegion,
  getForecast,
  getDay,
  riskTier,
} from "../data";

import {
  predictBatch,
  buildPredictionInput,
} from "../api";


export default function Ensemble({ regionId }) {

  const [day, setDay] = useState(1);

  const [predictions, setPredictions] = useState([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");


  const region = getRegion(regionId);

  const forecast = useMemo(
    () => getForecast(regionId),
    [regionId]
  );


  useEffect(() => {

    setDay(1);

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

        setPredictions(response.results || []);

      } catch (err) {

        console.error(err);

        setError(
          err.message ||
          "Failed to load XGBoost predictions."
        );

      } finally {

        setLoading(false);

      }
    }

    loadPredictions();

  }, [regionId]);


  const selectedForecast =
    forecast.find((item) => item.day === day) ||
    forecast[0];

  const selectedPrediction =
    predictions[day - 1];


  const maxSpread =
    Math.max(
      ...forecast.map(
        (item) => Number(item.spread || 0)
      ),
      1
    );


  const probability =
    selectedPrediction
      ? Math.round(
          Number(
            selectedPrediction.bust_probability || 0
          ) * 100
        )
      : 0;


  const expectedError =
    selectedPrediction
      ? Number(
          selectedPrediction.estimated_error_mm || 0
        ).toFixed(1)
      : "—";


  const risk =
    riskTier(probability);


  return (
    <div className="content">

      <div className="hero">

        <div>

          <div className="hero-loc">
            LIVE MODEL UNCERTAINTY
          </div>

          <h1 className="hero-name">
            {region.name}
          </h1>

          <div className="hero-meta">
            XGBoost uncertainty analysis across
            the 10-day forecast horizon
          </div>

        </div>


        <div className="tab-row">

          {LEAD_DAYS.map((dd) => (

            <button
              key={dd}
              className={
                dd === day ? "active" : ""
              }
              onClick={() => setDay(dd)}
            >
              Day {dd}
            </button>

          ))}

        </div>

      </div>


      {loading && (

        <div className="panel">

          <div className="panel-body">

            Loading live XGBoost predictions...

          </div>

        </div>

      )}


      {error && (

        <div className="panel">

          <div className="panel-body">

            <div className="stat-note">
              {error}
            </div>

          </div>

        </div>

      )}


      {!loading && selectedPrediction && (

        <>

          <div className="grid">

            <div className="panel">

              <div className="panel-head">

                <span className="panel-title">
                  XGBOOST BUST PROBABILITY
                </span>

              </div>

              <div className="panel-body">

                <div className="big-stat">
                  {probability}%
                </div>

                <div className="big-stat-label">
                  Probability of forecast bust
                </div>

                <div className="bar-row mt14">

                  <div className="br-label">
                    Risk
                  </div>

                  <div className="br-track">

                    <div
                      className="br-fill"
                      style={{
                        width: `${probability}%`,
                        background:
                          `var(--${risk})`,
                      }}
                    />

                  </div>

                  <div className="br-val">
                    {risk.toUpperCase()}
                  </div>

                </div>

              </div>

            </div>


            <div className="panel">

              <div className="panel-head">

                <span className="panel-title">
                  EXPECTED FORECAST ERROR
                </span>

              </div>

              <div className="panel-body">

                <div className="big-stat">
                  {expectedError} mm
                </div>

                <div className="big-stat-label">
                  XGBoost estimated error
                </div>

                <div className="stat-note mt14">

                  Higher expected error means
                  lower forecast reliability.

                </div>

              </div>

            </div>


            <div className="panel">

              <div className="panel-head">

                <span className="panel-title">
                  ENSEMBLE SPREAD INPUT
                </span>

              </div>

              <div className="panel-body">

                <div className="big-stat">
                  {selectedForecast?.spread ?? "—"} mm
                </div>

                <div className="big-stat-label">
                  Forecast disagreement supplied
                  to XGBoost
                </div>

              </div>

            </div>

          </div>


          <div className="panel mt14">

            <div className="panel-head">

              <span className="panel-title">
                FORECAST UNCERTAINTY ACROSS LEAD TIME
              </span>

            </div>

            <div className="panel-body">

              <div
                className="flex"
                style={{
                  gap: 6,
                  alignItems: "flex-end",
                  height: 160,
                }}
              >

                {forecast.map((item, index) => {

                  const prediction =
                    predictions[index];

                  const probabilityValue =
                    prediction
                      ? Number(
                          prediction.bust_probability || 0
                        ) * 100
                      : 0;

                  const height =
                    Math.max(
                      6,
                      Math.round(
                        (probabilityValue / 100) * 130
                      )
                    );

                  const active =
                    item.day === day;

                  return (

                    <div
                      key={item.day}
                      style={{
                        flex: 1,
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        gap: 6,
                        cursor: "pointer",
                      }}
                      onClick={() =>
                        setDay(item.day)
                      }
                    >

                      <div
                        style={{
                          width: "100%",
                          height,
                          borderRadius:
                            "6px 6px 2px 2px",
                          background: active
                            ? "var(--info)"
                            : "rgba(255,255,255,.14)",
                        }}
                        title={
                          `Day ${item.day}: ` +
                          `${Math.round(probabilityValue)}% bust probability`
                        }
                      />

                    </div>

                  );

                })}

              </div>


              <div className="flex between mt8 small muted">

                {forecast.map((item) => (

                  <span key={item.day}>
                    D{item.day}
                  </span>

                ))}

              </div>

            </div>

          </div>


          <div className="grid mt14">

            <div className="panel">

              <div className="panel-head">

                <span className="panel-title">
                  MODEL INPUTS — DAY {day}
                </span>

              </div>

              <div className="panel-body">

                <div className="bar-row">

                  <div className="br-label">
                    Forecast rainfall
                  </div>

                  <div className="br-track">

                    <div
                      className="br-fill"
                      style={{
                        width: `${Math.min(
                          100,
                          Number(
                            selectedForecast?.rainRaw || 0
                          ) * 1.5
                        )}%`,
                        background:
                          "var(--info)",
                      }}
                    />

                  </div>

                  <div className="br-val">
                    {selectedForecast?.rainRaw ?? 0} mm
                  </div>

                </div>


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
                            selectedForecast?.spread || 0
                          ) * 14
                        )}%`,
                        background:
                          "var(--info)",
                      }}
                    />

                  </div>

                  <div className="br-val">
                    {selectedForecast?.spread ?? 0} mm
                  </div>

                </div>

              </div>

            </div>


            <div className="panel">

              <div className="panel-head">

                <span className="panel-title">
                  INTERPRETATION
                </span>

              </div>

              <div className="panel-body">

                <div className="stat-note">

                  For Day {day}, the trained
                  XGBoost classifier estimates a{" "}
                  <strong>
                    {probability}%
                  </strong>{" "}
                  probability of a forecast bust.

                </div>

                <div className="stat-note mt14">

                  Expected forecast error:
                  <strong>
                    {" "}{expectedError} mm
                  </strong>.

                </div>

                <div className="stat-note mt14">

                  Ensemble spread is used as
                  an uncertainty signal in the
                  prediction pipeline.

                </div>

              </div>

            </div>

          </div>

        </>

      )}

    </div>
  );
}