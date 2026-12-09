# EDI forecast bust API

From the project root, start the backend with:

```powershell
python -B -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open Swagger at `http://127.0.0.1:8000/docs` or use `/openapi.json` for request and response schemas. The default is offline replay of the genuine 2025-11-01 00:00 UTC cycle. The existing Phase 2B forecast cache and Parquet file under `data_processed/genuine_open_meteo/` supply replay and history. Startup checks the model bundle and the historical dataset digest. Model inference, replay, and history perform no database writes.

For current forecasts, start a new process with `$env:FORECAST_MODE = "live"`. The service selects a recent explicitly initialized 00:00 UTC cycle. Without an explicit date it uses an eight-hour publication buffer. The chosen initialization and valid windows are included in every response. A live response may use the 15-minute cache or a marked stale fallback for the requested cycle. When the date is omitted, it may also use one of the previous two cached cycles while the requested cycle refreshes or is unavailable. Replay always reads the Phase 2B archive and accepts only dates present there.

The live cache coordinates one refresh per cycle per process and serves eligible fallback immediately. Forecast requests share one 10-second provider deadline, including batch requests and retries. Upstream calls make at most two attempts, with a 30-second cooldown after failure. Structured log events report attempts, latency, cache hits, and fallback.

`initialization_age_seconds` and `data_origin.retrieval_age_seconds` are snapshots at response time for current forecasts. `data_origin.retrieval_freshness` describes the retrieval independently of older-cycle fallback. `forecast_window_status` is `upcoming`, `in_progress`, or `elapsed` based on the 24-hour accumulation interval. A recent retrieval can contain elapsed forecast windows.

## Canonical routes

City names are case-sensitive. Supported cities are Pune, Mumbai, Delhi, Chennai, and Guwahati. Valid leads are integers 1–7. The optional `init` parameter is a UTC calendar date, interpreted as 00:00 UTC, and `mode` is `current` or `replay`.

| Method and route | Input | Response |
|---|---|---|
| GET `/` | — | Message and links to docs and readiness. |
| GET `/api/health` | — | Status, model state/version, replay-cache status, dataset readiness, and configured forecast mode. HTTP 503 if the model is unavailable or configured offline mode lacks its default replay. Live readiness does not probe the external provider. |
| GET `/api/model-info` | — | Version, classifier, training coverage, feature order, supported scope, decision threshold, and limitations. |
| POST `/api/predict` | Point request | One prediction. |
| POST `/api/predict-batch` | `{"points":[...]}`, 1–100 point requests | `{"count":n,"results":[...]}` in request order. |
| GET `/api/dashboard` | `lead_day` (default 1), `init`, `mode` | Five prediction records in `count/results`. |
| GET `/api/forecast/{city}` | `init`, `mode` | Seven prediction records in ascending lead order. |
| GET `/api/bust-map`, `/api/bust-map/bbox` | `lead_day`, `init`, `mode`; optional `min_lat,max_lat,min_lon,max_lon` | GeoJSON FeatureCollection with cycle/origin/lead metadata and city predictions as properties. Coordinates are `[longitude, latitude]`. |
| GET `/api/explain/{city}` | `lead_day`, `init`, `mode` | A prediction and explanation with base value, raw output, ordered local contributions and saved global importance. |
| GET `/api/benchmarks` | — | Frozen Phase 3 evaluation JSON plus verification reference. Read `test.overall`, `test.by_city`, and `test.by_lead_day` for the untouched holdout. Coverage and flags accompany subgroup metrics. `/api/historical-stats` and `/api/analytics[/summary]` are compatible URL aliases for the same object. |
| GET `/api/history` | Optional `city`, `init`, `lead_day`, `offset` (default 0), `limit` (1–500, default 100) | `count` before pagination, `offset`, and `results`. Exact filtering returns an empty list for no matches. |

## Requests and response examples

Replay request to `POST /api/predict`:

```json
{"city":"Mumbai","lead_day":1,"init":"2025-10-15","mode":"replay"}
```

The optional `features` object takes all 12 exact names from `GET /api/model-info`. It requires `init` and must omit `mode`. Values must be finite and use the training units. The server checks the lead, calendar, and summary ordering. The resulting origin is `caller_supplied` with unverified provenance. Browser clients should normally omit this object and let the backend reconstruct features from IFS.

Selected response fields from the replay request:

```json
{
  "city": "Mumbai",
  "lead_day": 1,
  "forecast_init_utc": "2025-10-15T00:00:00Z",
  "forecast_valid_utc": "2025-10-16T00:00:00Z",
  "accumulation_start_utc": "2025-10-15T00:00:00Z",
  "accumulation_end_utc": "2025-10-16T00:00:00Z",
  "forecast_rainfall_mm": 0.2,
  "bust_probability": 0.004629796767374992,
  "is_bust": false,
  "risk_level": "BELOW_THRESHOLD",
  "probability_threshold": 0.2,
  "model_version": "genuine-ifs-era5-v1",
  "data_origin": {
    "mode": "historical_replay",
    "delivery": "historical_cache",
    "freshness": "historical",
    "fetched_at_utc": null
  }
}
```

The prediction also contains city coordinates, `forecast_grid`, forecast source, and ERA5 reference provenance. History adds `era5_grid`, `era5_rainfall_mm`, `signed_rainfall_error_mm`, `absolute_rainfall_error_mm`, `actual_bust`, `quality_flag`, `split`, and `retrospective_prediction: true`. For the same Mumbai example the ERA5 value is 0.2 mm, both errors are 0.0 mm, and `actual_bust` is false. The IFS rainfall was archived from the issued forecast. The bust probability was generated retrospectively by this model. Use test-partition records for held-out examples.

The optional-to-consume `weather` response object exposes the existing 24-hour forecast summaries for display. It provides mean, minimum, and maximum temperature in Celsius, mean relative humidity and cloud cover in percent, and mean and maximum wind speed in metres per second. The inference feature schema is unchanged.

Display `is_bust` and `risk_level` as returned. The two labels reflect the frozen 0.20 probability threshold. Indicate the origin, freshness, and initialization near current and replay data. The explanation contributions sum with the base value to the raw model log-odds shown as `raw_model_output`. Plot their signed values on that scale. The benchmark includes explicit insufficient-sample flags. ERA5 is gridded reanalysis. This system is a five-city evaluation demonstration.

Validation errors return HTTP 422 with `detail:[{loc,msg,type}]`. Unavailable forecast or model responses use a structured object, for example:

```json
{"detail":{"code":"forecast_unavailable","message":"The requested initialized IFS cycle is unavailable."}}
```

An uncached replay date returns HTTP 404. Missing genuine assets or unavailable current data without a usable current cache return HTTP 503. The experimental regressor is stored in the bundle and omitted from the forecast API response.

The original SIH demo routes are opt-in through `$env:ENABLE_LEGACY_DEMO = "1"`. Their URLs are prefixed by `/legacy` and their responses carry `X-Forecast-Data-Scope: legacy-synthetic-demo`. The release frontend uses the genuine API routes.
