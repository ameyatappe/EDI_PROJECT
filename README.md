# AI-Based-Forecast-Bust-Detection-for-Medium-Range-Weather-Forecasts

## Project overview

This Engineering Design and Innovation project estimates the probability that a 24-hour ECMWF IFS rainfall forecast differs from ERA5 by more than 20 mm. The evaluated scope is Pune, Mumbai, Delhi, Chennai and Guwahati at forecast leads 1 to 7.

A React/Vite frontend calls the FastAPI backend for current forecasts, historical replay, seven-day forecasts, a regional risk map, local SHAP explanations, ERA5 verification history and model benchmarks. Forecast views share the selected cycle. Model inference uses the frozen local bundle; the frontend bundles its weather imagery for offline use.

Open-Meteo provides initialized ECMWF IFS HRES deterministic forecasts through its Single Runs API and ECMWF ERA5 precipitation through its historical API. The pipeline retains cycle initialization, lead and matched UTC accumulation windows. ERA5 is gridded reanalysis. The model uses forecast-derived rainfall and atmospheric summaries plus lead and calendar features, with chronological partitions and separate validation blocks for model selection, calibration and threshold selection.

### Held-out evaluation

The frozen October to December 2025 holdout contains 3,220 rows across 92 cycles, with 49 verified busts. At the approved probability threshold of 0.20, the calibrated classifier found 17 busts, missed 32, and raised 20 false positives.

| Metric | Held-out result |
| --- | ---: |
| Precision | 45.9% |
| Recall | 34.7% |
| F1 | 0.395 |
| Average precision | 0.410 |
| ROC AUC | 0.967 |
| Brier score, calibrated / raw | 0.01140 / 0.04391 |

The rare positive class makes overall accuracy a poor summary of performance. The experimental XGBoost correction reduced rainfall MAE from 1.783 to 1.723 mm on this holdout. The release API serves the classifier. See [the frozen evaluation](models/genuine-ifs-era5-v1/evaluation.json), [demo guide](DEMO_GUIDE.md), and [technical notes](TECHNICAL_NOTES.md).

## Genuine historical rainfall dataset

From the repository root, run these commands with the project's Python dependencies available.

```powershell
python -B scripts/acquire_historical.py
python -B scripts/preprocess_historical.py
python -B scripts/test_historical_preprocessing.py -v
```

Acquisition uses the free Open-Meteo endpoints for non-commercial use. Re-running the acquisition skips cached responses. For the calendar-year 2025 fallback, pass `--year-2025-only` to both data scripts. The cache, request log, Parquet file, and dataset manifest are under `data_processed/genuine_open_meteo/`.

The Parquet file pairs ECMWF IFS HRES forecasts from the 00:00 UTC cycle with ECMWF ERA5 reanalysis for the same 24-hour intervals. ERA5 precipitation is a gridded reference. The manifest records attribution, checks, data provenance, the feature allowlist, and chronological partitions. Use its `feature_columns` for inference and exclude rows marked `purged` from training and evaluation.

## Phase 3 model bundle

```powershell
python -B scripts/train_genuine_forecast.py --output models/genuine-ifs-era5-reproduction
python -B scripts/test_genuine_forecast.py -v
```

`models/genuine-ifs-era5-v1/` holds the evaluated bundle. `genuine_forecast.py` defines the ordered feature contract, forecast-only transformation, and local inference loader. The classifier predicts whether the 24-hour absolute rainfall error relative to ERA5 exceeds 20 mm. The signed-error regressor uses ERA5 minus forecast. Keep the bundle's frozen probability threshold and its validation-fitted calibration together with the classifier.

See the [backend API guide](backend/README.md) for startup, offline replay, and frontend integration.

## Release startup and demonstration

Use Python 3.14 and Node 24 with npm 11 for the validated setup. From the repository root, install the dependencies on a fresh environment:

```powershell
python -m pip install -r requirements.txt "scikit-learn==1.9.0" "xgboost==3.4.1" "joblib==1.5.3"
```

The approved `models/genuine-ifs-era5-v1/` bundle is tracked in Git. Restore the existing Phase 2B `data_processed/genuine_open_meteo/` snapshot into the checkout. Offline startup requires `cache/forecast/2025-11-01_2025-11-01.json`. The second demo requires `cache/forecast/2025-10-15_2025-10-15.json`. History requires `forecast_era5_daily.parquet` (SHA-256 `a8f5bf1c583b1da173b44c9ba7e5ba321d47436e0ef4c3fed3e55e075703c8c9`). Restore the complete forecast and reference caches and `dataset_manifest.json` to reproduce the historical checks. The Git checkout alone lacks these assets. Preserve the approved snapshot to reproduce the verified results.

Start the backend from the repository root in one terminal:

```powershell
$env:FORECAST_MODE = "offline" # Use "live" for current IFS cycles
python -B -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run build
npm.cmd run preview -- --host 127.0.0.1
```

Open [the frontend](http://127.0.0.1:4173), [API readiness](http://127.0.0.1:8000/api/health), or [API documentation](http://127.0.0.1:8000/docs). For development, `npm.cmd run dev` serves [localhost:5173](http://localhost:5173). Use these local startup commands for the validated release.

- In **Historical Replay**, select Guwahati, 1 November 2025, lead 1. IFS forecasts 72.8 mm and ERA5 verifies 39.2 mm. The signed error is −33.6 mm, with a calibrated bust probability of 52.8%. The forecast displays the heavy-rain background.
- Select Mumbai, 15 October 2025, lead 1. IFS and ERA5 both give 0.2 mm. History records zero error and no verified bust.
- In **Live Forecast**, check the displayed UTC initialization and freshness. This mode requires the free Open-Meteo provider or a usable current cache. A stale fallback is labeled. Without a usable cycle the API reports unavailability. Keep `current_cache/` if a previously retrieved cycle needs to be available as a fallback.

The evaluated scope is five cities and leads 1–7. The weather summaries cover 24-hour forecast windows. ERA5 is gridded reanalysis, and current forecasts cannot yet be verified against ERA5 in the app. Holdout busts are sparse, especially by city and lead. This is a demonstration and evaluation system.

For regression checks, install `pytest`, `httpx` and `requests` in the same environment, keep the backend running on port 8000, then run `python -B -m pytest -q -p no:cacheprovider` at the root and `node --test tests/forecast-cycle.test.mjs` in `frontend/`. The optional legacy GRIB smoke test skips when its local sample or decoder is unavailable.


## Restore the local release backup

Extract the release ZIP into a new directory and use the extracted folder as the project root. PowerShell example, run from the original project root:

```powershell
$archive = Get-ChildItem ./artifacts/releases/forecast-bust-release-*.zip | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Expand-Archive -LiteralPath $archive.FullName -DestinationPath ./edi-release-restored
cd ./edi-release-restored
```

The ZIP already contains the approved model bundle, forecast and reference caches, the Parquet dataset and manifest, and bundled weather assets. Install Python and Node dependencies using the startup commands above, then start in offline mode and check readiness. The ZIP includes `RELEASE_MANIFEST.json` with the source commit and SHA-256 digests. Dependency installation on a new machine needs package registry access or a populated local package cache. Live mode additionally needs provider access or a usable locally retrieved current cycle. A ZIP SHA-256 sidecar sits beside the backup.
