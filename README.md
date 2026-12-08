# AI-Based-Forecast-Bust-Detection-for-Medium-Range-Weather-Forecasts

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
