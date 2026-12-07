import React, { useEffect, useMemo, useState } from "react";
import { getRegion, riskTier } from "../data";
import { getHistory, getAnalytics } from "../api";

/* ============================================================
   HISTORY — REAL SQLITE DATA

   FastAPI
      ↓
   SQLite predictions table
      ↓
   /api/history
      ↓
   React History page
   ============================================================ */

export default function History({ regionId }) {
  const [history, setHistory] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const region = getRegion(regionId);

  useEffect(() => {
    let cancelled = false;

    async function loadHistory() {
      setLoading(true);
      setError(null);

      try {
        const [historyResponse, analyticsResponse] =
          await Promise.all([
            getHistory(100),
            getAnalytics(),
          ]);

        if (cancelled) return;

        const rows = Array.isArray(historyResponse)
          ? historyResponse
          : historyResponse?.results || [];

        setHistory(rows);
        setAnalytics(analyticsResponse);
      } catch (err) {
        if (!cancelled) {
          console.error("History loading failed:", err);
          setError(err.message || "Failed to load history");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadHistory();

    return () => {
      cancelled = true;
    };
  }, [regionId]);

  /* ---------------------------------------------------------
     Match known frontend locations where possible
     --------------------------------------------------------- */

  const regionRows = useMemo(() => {
    if (!history.length) return [];

    return history.filter((item) => {
      const lat = Number(item.latitude);
      const lon = Number(item.longitude);

      return Math.abs(lat - Number(region.lat)) < 0.15 &&
             Math.abs(lon - Number(region.lon)) < 0.15;
    });
  }, [history, region]);

  const visibleRows =
    regionRows.length > 0 ? regionRows : history;

  return (
    <div className="content">

      {/* ======================================================
          HERO
          ====================================================== */}
      <div className="hero">
        <div>
          <div className="hero-loc">
            PREDICTION HISTORY
          </div>

          <h1 className="hero-name">
            {region.name}
          </h1>

          <div className="hero-meta">
            Historical XGBoost predictions stored in SQLite
          </div>
        </div>

        <div className="hero-right">
          <div className="hero-note">
            Every prediction generated through the FastAPI
            inference pipeline is persisted for later analysis.
          </div>
        </div>
      </div>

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
            <b>History error:</b> {error}
          </div>
        </div>
      )}

      {/* ======================================================
          ANALYTICS SUMMARY
          ====================================================== */}
      <div className="grid-thirds">

        <div className="panel mini-card">
          <div className="panel-title">
            TOTAL PREDICTIONS
          </div>

          <div className="big-stat mt8">
            {analytics
              ? analytics.total_predictions
              : "—"}
          </div>

          <div className="big-stat-label">
            Saved in SQLite
          </div>
        </div>

        <div className="panel mini-card">
          <div className="panel-title">
            BUST RATE
          </div>

          <div className="big-stat mt8">
            {analytics
              ? Number(analytics.bust_rate).toFixed(2) + "%"
              : "—"}
          </div>

          <div className="big-stat-label">
            Historical model outputs
          </div>
        </div>

        <div className="panel mini-card">
          <div className="panel-title">
            AVG EXPECTED ERROR
          </div>

          <div className="big-stat mt8">
            {analytics
              ? Number(
                  analytics.average_expected_error_mm
                ).toFixed(1) + " mm"
              : "—"}
          </div>

          <div className="big-stat-label">
            XGBoost regressor
          </div>
        </div>

      </div>

      {/* ======================================================
          HISTORY TABLE
          ====================================================== */}
      <div className="panel mt14">

        <div className="panel-head">
          <span className="panel-title">
            SAVED MODEL PREDICTIONS
          </span>

          <span className="chip chip-info">
            {loading
              ? "LOADING"
              : `${visibleRows.length} RECORDS`}
          </span>
        </div>

        <div className="panel-body">

          {loading && (
            <div className="stat-note">
              Loading predictions from SQLite...
            </div>
          )}

          {!loading && visibleRows.length === 0 && (
            <div className="stat-note">
              No saved predictions found yet.
            </div>
          )}

          {!loading &&
            visibleRows.map((item) => {

              const probability = Math.round(
                Number(item.bust_probability || 0) * 100
              );

              const tier = riskTier(probability);

              return (
                <div
                  className="list-row"
                  key={item.id}
                  style={{
                    padding: "12px 0",
                    gap: 12,
                  }}
                >

                  {/* Risk indicator */}
                  <span
                    className="lr-dot"
                    style={{
                      color: `var(--${tier})`,
                    }}
                  />

                  {/* Main information */}
                  <div
                    style={{
                      flex: 1,
                      minWidth: 0,
                    }}
                  >
                    <div className="lr-title">
                      Prediction #{item.id}
                      {" · "}
                      Day {Number(
                        item.lead_time_days
                      )}
                    </div>

                    <div className="lr-sub">
                      {Number(item.latitude).toFixed(2)},
                      {" "}
                      {Number(item.longitude).toFixed(2)}
                      {" · "}
                      Rain:{" "}
                      {Number(
                        item.forecast_rain || 0
                      ).toFixed(1)}
                      {" mm"}
                      {" · "}
                      Spread:{" "}
                      {Number(
                        item.ensemble_spread || 0
                      ).toFixed(1)}
                      {" mm"}
                    </div>
                  </div>

                  {/* Probability */}
                  <div
                    style={{
                      minWidth: 70,
                      textAlign: "right",
                    }}
                  >
                    <div
                      className="lr-title"
                      style={{
                        color: `var(--${tier})`,
                        fontWeight: 700,
                      }}
                    >
                      {probability}%
                    </div>

                    <div className="lr-sub">
                      bust probability
                    </div>
                  </div>

                  {/* Expected error */}
                  <div
                    style={{
                      minWidth: 90,
                      textAlign: "right",
                    }}
                  >
                    <div className="lr-title">
                      {Number(
                        item.estimated_error_mm || 0
                      ).toFixed(1)}
                      {" mm"}
                    </div>

                    <div className="lr-sub">
                      expected error
                    </div>
                  </div>

                  {/* Risk */}
                  <span
                    className={`chip chip-${tier}`}
                    style={{
                      minWidth: 72,
                      textAlign: "center",
                    }}
                  >
                    {item.risk_level || "NORMAL"}
                  </span>

                </div>
              );
            })}

        </div>
      </div>

      {/* ======================================================
          MODEL INFORMATION
          ====================================================== */}
      <div className="panel mt14">

        <div className="panel-head">
          <span className="panel-title">
            DATABASE + MODEL PIPELINE
          </span>
        </div>

        <div className="panel-body">

          <div className="grid-thirds">

            <div>
              <div className="panel-title">
                CLASSIFIER
              </div>

              <div className="stat-note mt8">
                XGBoost bust classifier
              </div>
            </div>

            <div>
              <div className="panel-title">
                REGRESSOR
              </div>

              <div className="stat-note mt8">
                Expected forecast error
              </div>
            </div>

            <div>
              <div className="panel-title">
                STORAGE
              </div>

              <div className="stat-note mt8">
                SQLite prediction history
              </div>
            </div>

          </div>

        </div>
      </div>

    </div>
  );
}