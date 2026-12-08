# Technical notes for viva preparation

## Architecture and data flow

- React and Vite handle the globe, city and lead selection, regional map, timeline, explanations and history. FastAPI is the boundary for cycle resolution, feature reconstruction, inference and provenance. Forecast requests use a resolved initialization across views to keep weather and model outputs aligned.
- `scripts/acquire_historical.py` requests initialized deterministic ECMWF IFS HRES from Open-Meteo Single Runs and ERA5 from Open-Meteo's historical API. `scripts/preprocess_historical.py` validates provider units and aligns hourly samples. Each row joins a city, 00:00 UTC initialization and lead with the matching 24-hour ERA5 interval. The lead-1 interval ends 24 hours after initialization. The precipitation accumulation uses the 24 hour-ending values after the window start, through its end. The source grids can differ.
- `genuine_forecast.py` defines the ordered feature contract shared by training and inference. Its 12 features cover lead, valid-date calendar terms, forecast rainfall, mean/min/max temperature, mean relative humidity, mean sea-level pressure, mean/max wind speed and mean cloud cover. The model has no ensemble spread term.

## Leakage prevention and evaluation

ERA5 defines the target and supplies retrospective verification. Inference uses forecast and calendar inputs. The signed target is ERA5 minus IFS rainfall, and the classification target is an absolute error strictly greater than 20 mm. The 20 mm label definition and the 0.20 probability decision threshold serve different purposes.

Training uses 468 cycles through June 2025. Chronological splits group cities and leads by initialization. Purged cycles near partition boundaries keep 7-day valid windows from crossing into the next partition. July validation selects the model, August fits the calibrator, and September selects the threshold, with extra gaps between the validation blocks. October through December 2025 is the untouched holdout. Multiple rows share a cycle, so the number of rows exceeds the number of distinct forecast initializations.

## Algorithms and serving decisions

- The approved logistic classifier produces raw log-odds. A sigmoid fitted on the calibration block, using the frozen slope and intercept, maps the raw margin to probability. The independent threshold block selected 0.20. Held-out Brier scores were 0.04391 before calibration and 0.01140 after calibration.
- LinearSHAP explains the classifier in raw log-odds. The base value and signed contributions sum to its raw margin. The bundle also records TreeSHAP for the experimental XGBoost regressor, which predicts signed rainfall error. Regression is evaluated offline and excluded from the forecast API.
- The backend validates the model bundle and checks the historical Parquet digest against model provenance. Replay reads the cached issued forecast. History pairs it with ERA5 and identifies model probabilities as retrospective. Live mode exposes provenance and freshness, explicitly labels stale or older-cycle fallback, and returns unavailability when a usable cycle is absent.
- The holdout covers one quarter and contains only 49 positives. City- and lead-level metrics can have sparse support. The system is scoped to five Indian cities and seven leads, using deterministic data and gridded reanalysis. It has no operational warning function.

See the [frozen evaluation](models/genuine-ifs-era5-v1/evaluation.json) and [API guide](backend/README.md).
