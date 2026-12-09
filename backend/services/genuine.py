"""Serve the frozen deterministic IFS/ERA5 demonstration model."""
from datetime import UTC, date, datetime, time, timedelta
import hashlib
import json
import logging
import math
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd

from genuine_forecast import BUST_MM, FEATURES, GenuineForecastModel, feature_matrix, probabilities
from scripts.acquire_historical import CITIES, DATA, UNITS, request_details
from scripts.preprocess_historical import city_responses, hourly_values

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "genuine-ifs-era5-v1"
VERSION = "genuine-ifs-era5-v1"
REPLAY_DATE = date(2025, 11, 1)
SOURCE = "Open-Meteo Single Runs API / ECMWF IFS HRES (ecmwf_ifs)"
REFERENCE = "ECMWF ERA5 gridded reanalysis via Open-Meteo"
SCOPE = "EDI demonstration for five evaluated cities and leads 1–7"
CACHE_TTL = timedelta(minutes=15)
logger = logging.getLogger(__name__)


class ForecastError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def timestamp(day):
    return datetime.combine(day, time.min, tzinfo=UTC)


def probability_fields(probability, threshold):
    flagged = probability >= threshold
    return {"bust_probability": float(probability), "is_bust": bool(flagged),
            "risk_level": "BUST_FLAGGED" if flagged else "BELOW_THRESHOLD"}


class ForecastArchive:
    def __init__(self, directory=DATA, offline=True, clock=None):
        self.directory = directory
        self.offline = offline
        self.clock = clock or (lambda: datetime.now(UTC))
        self.lock = Lock()

    def replay_path(self, day):
        return self.directory / "cache" / "forecast" / f"{day}_{day}.json"

    def current_path(self, day):
        return self.directory / "current_cache" / f"{day}.json"

    def _decode(self, day, payload):
        records = {}
        for city, response, grid in city_responses(payload):
            data = hourly_values(response, timestamp(day), 192, UNITS)
            if any(
                value is None or not isinstance(value, (float, int)) or not math.isfinite(value)
                or (field == "precipitation" and value < 0)
                for field in UNITS for value in data[field][1:169]
            ):
                raise ValueError("required forecast hours are incomplete")
            records[city] = (data, grid)
        return records

    def _cached_current(self, day):
        try:
            payload = json.loads(self.current_path(day).read_bytes())
            fetched = datetime.fromisoformat(payload["fetched_at"])
            if fetched.utcoffset() != timedelta(0) or fetched > self.clock():
                raise ValueError("invalid cache timestamp")
            return self._decode(day, payload["response"]), fetched
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _download(self, day):
        endpoint, params = request_details("forecast", day, day)
        url = endpoint + "?" + urlencode(params)
        for attempt in range(2):
            try:
                with urlopen(url, timeout=5) as response:
                    content = response.read(500_001)
                if len(content) > 500_000:
                    raise ValueError("oversized forecast response")
                payload = json.loads(content)
                records = self._decode(day, payload)
                return records, payload, self.clock()
            except HTTPError as error:
                retry = error.code in (408, 429) or error.code >= 500
                error.close()
                if not retry or error.code == 429:
                    break
            except (URLError, OSError, ValueError, KeyError, TypeError):
                pass
            if attempt == 0:
                sleep(0.25)
        raise ForecastError(503, "forecast_unavailable", "The requested initialized IFS cycle is unavailable.")

    def _write_cache(self, day, payload, fetched):
        path = self.current_path(day)
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            try:
                json.dump({"fetched_at": fetched.isoformat(), "response": payload}, stream)
                stream.close()
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)

    def get(self, mode=None, day=None):
        mode = mode or ("replay" if self.offline else "current")
        if mode == "replay":
            day = day or REPLAY_DATE
            try:
                records = self._decode(day, json.loads(self.replay_path(day).read_bytes()))
            except FileNotFoundError as error:
                raise ForecastError(404, "replay_not_found", "No genuine cached forecast for this replay date.") from error
            except (ValueError, OSError, KeyError, TypeError) as error:
                raise ForecastError(503, "replay_invalid", "The genuine replay cache could not be read.") from error
            return day, records, {"mode": "historical_replay", "delivery": "historical_cache",
                                  "freshness": "historical", "fetched_at_utc": None}
        now = self.clock()
        latest = (now - timedelta(hours=8)).date()
        # Explicit current queries can request today's cycle earlier and handle upstream lag.
        requested = day or latest
        if requested > now.date() or requested < latest - timedelta(days=2):
            raise ForecastError(422, "current_cycle_out_of_range",
                                "Current mode accepts recent UTC cycles. Use replay for the historical cache.")
        if self.offline:
            raise ForecastError(503, "offline_mode", "Current retrieval is disabled in offline demonstration mode.")
        with self.lock:
            cached = self._cached_current(requested)
            if cached and now - cached[1] <= CACHE_TTL:
                return requested, cached[0], self._current_meta("cache", "recent", cached[1])
            try:
                records, payload, fetched = self._download(requested)
                try:
                    self._write_cache(requested, payload, fetched)
                except OSError:
                    logger.warning("Could not save current forecast cache", exc_info=True)
                return requested, records, self._current_meta("upstream", "fresh", fetched)
            except ForecastError:
                if cached:
                    return requested, cached[0], self._current_meta("cache_fallback", "stale", cached[1])
                if day is None:
                    for previous in (requested - timedelta(days=1), requested - timedelta(days=2)):
                        older = self._cached_current(previous)
                        if older:
                            return previous, older[0], self._current_meta("cache_fallback", "older_cycle", older[1])
                raise

    @staticmethod
    def _current_meta(delivery, freshness, fetched):
        return {"mode": "current", "delivery": delivery, "freshness": freshness,
                "fetched_at_utc": fetched.isoformat()}


class GenuineService:
    def __init__(self, directory=MODEL_DIR, archive=None, *, load_regressor=True):
        self.archive = archive or ForecastArchive()
        self.model = GenuineForecastModel(directory, load_regressor=load_regressor)
        meta = self.model.metadata
        calibration = json.loads((directory / "calibration.json").read_bytes())
        self.evaluation = json.loads((directory / "evaluation.json").read_bytes())
        self.explanation = json.loads((directory / "classifier_explanations.json").read_bytes())
        if (meta["model_version"] != VERSION or self.model.kind != "logistic" or
                self.model.threshold != 0.20 or calibration["threshold"] != self.model.threshold or
                not self.model.calibration or self.model.calibration["method"] != "sigmoid" or
                calibration["calibration"] != self.model.calibration or
                not all(math.isfinite(self.model.calibration[key]) for key in ("slope", "intercept")) or
                self.model.calibration["slope"] <= 0 or self.evaluation["version"] != VERSION or
                tuple(self.explanation["feature_order"]) != FEATURES):
            raise ValueError("Bundle does not match the approved calibrated logistic model")
        self.history = None
        path = self.archive.directory / "forecast_era5_daily.parquet"
        if path.is_file():
            try:
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if digest != meta["dataset_sha256"]:
                    raise ValueError("Historical dataset digest differs from model provenance")
                self.history = pd.read_parquet(path)
            except (OSError, ValueError):
                logger.exception("Genuine historical dataset unavailable")

    def information(self):
        return {
            "model_version": VERSION, "classifier": "Calibrated Logistic Regression",
            "probability_threshold": self.model.threshold, "scope": SCOPE,
            "forecast_source": SOURCE, "verification_reference": REFERENCE,
            "supported_cities": list(CITIES), "supported_leads": list(range(1, 8)),
            "bust_definition": f"Absolute 24-hour forecast rainfall error exceeds {BUST_MM:g} mm relative to ERA5.",
            "feature_order": list(FEATURES),
            "training_coverage": self.evaluation["dataset_partitions"]["train"],
            "limitations": [
                "The evaluation covers five cities and a single held-out quarter.",
                "ERA5 is gridded reanalysis; forecast and verification grid points differ.",
                "Below threshold indicates a model classification and carries no reliability guarantee.",
                "Outputs are research demonstration scores, with no operational warning function.",
                "Signed-error regression is experimental and is excluded from these API responses.",
            ],
        }

    def score(self, records):
        result = probabilities(self.model.classifier, self.model.kind, feature_matrix(records),
                               self.model.calibration)
        if not np.isfinite(result).all() or ((result < 0) | (result > 1)).any():
            raise ForecastError(503, "prediction_unavailable", "The model returned invalid probabilities.")
        return result

    def result(self, city, day, lead, features, probability, origin, grid=None):
        end = timestamp(day) + timedelta(days=lead)
        return {
            "city": city, "latitude": CITIES[city][0], "longitude": CITIES[city][1],
            "forecast_grid": {"latitude": grid[0], "longitude": grid[1]} if grid else None,
            "forecast_init_utc": timestamp(day), "forecast_valid_utc": end,
            "accumulation_start_utc": end - timedelta(days=1), "accumulation_end_utc": end,
            "lead_day": lead, "forecast_rainfall_mm": features["forecast_rainfall_mm"],
            "weather": {
                "temperature_mean_c": features["forecast_temperature_mean_c"],
                "temperature_min_c": features["forecast_temperature_min_c"],
                "temperature_max_c": features["forecast_temperature_max_c"],
                "humidity_mean_pct": features["forecast_humidity_mean_pct"],
                "wind_mean_ms": features["forecast_wind_mean_ms"],
                "wind_max_ms": features["forecast_wind_max_ms"],
                "cloud_mean_pct": features["forecast_cloud_mean_pct"],
            },
            **probability_fields(probability, self.model.threshold),
            "probability_threshold": self.model.threshold, "model_version": VERSION,
            "forecast_source": ("Caller-supplied forecast features, unverified"
                                if origin["mode"] == "caller_supplied" else SOURCE),
            "verification_reference": REFERENCE, "data_origin": origin,
        }

    def local_explanation(self, features):
        matrix = feature_matrix(features)
        scaler, logistic = (step[1] for step in self.model.classifier.steps)
        contributions = scaler.transform(matrix)[0] * logistic.coef_[0]
        return {
            "method": "LinearSHAP", "scale": "raw model log-odds before calibration",
            "background": "training feature mean",
            "base_value": float(logistic.intercept_[0]),
            "raw_model_output": float(self.model.classifier.decision_function(matrix)[0]),
            "features": [{"name": key, "value": features[key], "contribution": float(value)}
                         for key, value in zip(FEATURES, contributions, strict=True)],
            "global_importance": self.explanation["global_importance"],
        }
