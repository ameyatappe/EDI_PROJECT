"""Serve the frozen deterministic IFS/ERA5 demonstration model."""
from concurrent.futures import Future, TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
import hashlib
from http.client import IncompleteRead
import json
import logging
import math
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import BoundedSemaphore, Lock, Thread
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd

from genuine_forecast import BUST_MM, FEATURES, GenuineForecastModel, feature_matrix
from scripts.acquire_historical import DATA, request_details
from scripts.provider_validation import CITIES, decode_json, forecast_batch

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "genuine-ifs-era5-v1"
VERSION = "genuine-ifs-era5-v1"
REPLAY_DATE = date(2025, 11, 1)
SOURCE = "Open-Meteo Single Runs API / ECMWF IFS HRES (ecmwf_ifs)"
REFERENCE = "ECMWF ERA5 gridded reanalysis via Open-Meteo"
SCOPE = "EDI demonstration for five evaluated cities and leads 1–7"
CACHE_TTL = timedelta(minutes=15)
# JSON hashes use Git LF bytes. The binary estimator is checked byte for byte.
APPROVED_ARTIFACTS = {
    "classifier.joblib": "ec8a7e8b00ca8c6ab0a440359b3d3a48b0b86a7e55b81d4ef478976b36732be4",
    "calibration.json": "9faa304064b6a024a2acbcf28d16467d7e27c01d7f23c27913443aa42644170b",
    "model_metadata.json": "38d96c09255c707c283f5771bd07392b3b5da06355edd1062b671f0b03d1f7d4",
    "classifier_explanations.json": "d49fab9bcfd5636796b43c16bdd3fa2eea3250bdc2a016d8f2be6575e14be11f",
    "evaluation.json": "3580e339780b28b4b3bdcf73e73df21d0c56497993a4c46247635fa5825ef401",
    "regressor.json": "bcd1f03f88795ad30bcdc9cb0af469debfb94f9f8a4430baf68f5ddfe76af5af",
}
REQUEST_BUDGET_SECONDS = 10
ATTEMPT_TIMEOUT_SECONDS = 3.5
OUTAGE_COOLDOWN_SECONDS = 30
MAX_RESPONSE_BYTES = 500_000
logger = logging.getLogger("uvicorn.error.forsure.forecast")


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


@dataclass
class CycleRefresh:
    lock: Lock = field(default_factory=Lock)
    flight: Future | None = None
    retry_at: float = 0
    cached: tuple | None = None


def log_event(event, day, **fields):
    logger.info("%s", json.dumps({"event": event, "cycle": str(day), **fields}))


def unavailable():
    return ForecastError(503, "forecast_unavailable", "The requested initialized IFS cycle is unavailable.")


class ForecastArchive:
    def __init__(self, directory=DATA, offline=True, clock=None, *, ticker=monotonic):
        self.directory = directory
        self.offline = offline
        self.clock = clock or (lambda: datetime.now(UTC))
        self.ticker = ticker
        self._cycles = {}
        self._registry_lock = Lock()
        # Another caller can wait on a flight, but no provider work is queued.
        self._worker_slots = BoundedSemaphore(4)

    def deadline(self):
        return self.ticker() + REQUEST_BUDGET_SECONDS

    def _state(self, day, oldest):
        with self._registry_lock:
            for expired in tuple(self._cycles):
                if expired < oldest:
                    del self._cycles[expired]
            if day not in self._cycles:
                self._cycles[day] = CycleRefresh()
            return self._cycles[day]

    def replay_path(self, day):
        return self.directory / "cache" / "forecast" / f"{day}_{day}.json"

    def current_path(self, day):
        return self.directory / "current_cache" / f"{day}.json"

    def _cached_current(self, day):
        try:
            payload = decode_json(self.current_path(day).read_bytes())
            if not isinstance(payload, dict) or not isinstance(payload.get("fetched_at"), str):
                return None
            fetched = datetime.fromisoformat(payload["fetched_at"])
            if fetched.utcoffset() != timedelta(0) or fetched > self.clock():
                raise ValueError("invalid cache timestamp")
            return forecast_batch(payload["response"], day), fetched
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _download(self, day, deadline=None):
        deadline = self.deadline() if deadline is None else deadline
        endpoint, params = request_details("forecast", day, day)
        url = endpoint + "?" + urlencode(params)
        for attempt in (1, 2):
            started = self.ticker()
            remaining = deadline - started
            if remaining <= 0:
                break
            log_event("provider_attempt", day, attempt=attempt)
            try:
                with urlopen(url, timeout=min(ATTEMPT_TIMEOUT_SECONDS, remaining)) as response:
                    content = bytearray()
                    while True:
                        if self.ticker() >= deadline:
                            raise TimeoutError("provider deadline")
                        chunk = response.read1(min(65536, MAX_RESPONSE_BYTES + 1 - len(content)))
                        if not chunk:
                            break
                        content.extend(chunk)
                        if len(content) > MAX_RESPONSE_BYTES:
                            raise ValueError("oversized forecast response")
                payload = decode_json(content)
                records = forecast_batch(payload, day)
                if self.ticker() >= deadline:
                    raise TimeoutError("provider deadline")
                log_event("provider_result", day, attempt=attempt, outcome="success",
                          latency_ms=round((self.ticker() - started) * 1000))
                return records, payload, self.clock()
            except HTTPError as error:
                failure = f"http_{error.code}"
                retry = error.code == 408 or error.code >= 500
                error.close()
            except (OSError, IncompleteRead, ValueError) as error:
                failure, retry = type(error).__name__, True
            log_event("provider_result", day, attempt=attempt, outcome="failure", reason=failure,
                      latency_ms=round((self.ticker() - started) * 1000))
            if not retry or attempt == 2 or self.ticker() + 0.25 >= deadline:
                break
            sleep(0.25)
        raise unavailable()

    def _refresh(self, day, state, flight, deadline):
        started = self.ticker()
        cached = None
        try:
            records, payload, fetched = self._download(day, deadline)
            if self.ticker() >= deadline:
                raise unavailable()
            try:
                self._write_cache(day, payload, fetched)
            except OSError:
                log_event("cache_write_failed", day)
            cached = records, fetched
        except ForecastError:
            pass
        except Exception:
            logger.exception("Unexpected forecast refresh failure for %s", day)
        finally:
            with state.lock:
                if cached is not None:
                    state.cached = cached
                    state.retry_at = 0
                else:
                    state.retry_at = self.ticker() + OUTAGE_COOLDOWN_SECONDS
                flight.set_result(cached)
                state.flight = None
                self._worker_slots.release()
            log_event("refresh_finished", day, outcome="success" if cached else "cooldown",
                      latency_ms=round((self.ticker() - started) * 1000))

    def _plan_refresh(self, day, state, deadline):
        with state.lock:
            cached = state.cached or self._cached_current(day)
            if cached and self.clock() - cached[1] <= CACHE_TTL:
                return cached, None, "cache_hit"
            if state.flight is not None:
                return cached, state.flight, "refreshing"
            now = self.ticker()
            if now < state.retry_at:
                return cached, None, "cooldown"
            if now >= deadline or not self._worker_slots.acquire(blocking=False):
                return cached, None, "refresh_unavailable"
            flight = Future()
            state.flight = flight
            try:
                Thread(target=self._refresh, args=(day, state, flight, deadline), daemon=True).start()
            except RuntimeError:
                state.flight = None
                self._worker_slots.release()
                return cached, None, "refresh_unavailable"
            return cached, flight, "refreshing"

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

    def get(self, mode=None, day=None, *, deadline=None):
        mode = mode or ("replay" if self.offline else "current")
        if mode == "replay":
            day = day or REPLAY_DATE
            try:
                records = forecast_batch(decode_json(self.replay_path(day).read_bytes()), day)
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
        deadline = self.deadline() if deadline is None else deadline
        oldest = latest - timedelta(days=2)
        state = self._state(requested, oldest)
        cached, flight, reason = self._plan_refresh(requested, state, deadline)
        if reason == "cache_hit":
            log_event("cache_hit", requested, freshness="recent")
            return requested, cached[0], self._current_meta("cache", "recent", cached[1])
        if cached:
            log_event("stale_fallback", requested, reason=reason)
            return requested, cached[0], self._current_meta("cache_fallback", "stale", cached[1])
        if day is None:
            for previous in (requested - timedelta(days=1), requested - timedelta(days=2)):
                previous_state = self._state(previous, oldest)
                with previous_state.lock:
                    older = previous_state.cached or self._cached_current(previous)
                if older:
                    log_event("stale_fallback", requested, reason=reason, served_cycle=str(previous))
                    return previous, older[0], self._current_meta("cache_fallback", "older_cycle", older[1])
        if flight is not None:
            try:
                result = flight.result(timeout=max(0, deadline - self.ticker()))
            except FutureTimeout:
                reason = "deadline"
                log_event("refresh_wait_timeout", requested)
            else:
                if result is not None:
                    records, fetched = result
                    return requested, records, self._current_meta("upstream", "fresh", fetched)
                reason = "refresh_failed"
        log_event("current_unavailable", requested, reason=reason)
        raise unavailable()

    @staticmethod
    def _current_meta(delivery, freshness, fetched):
        return {"mode": "current", "delivery": delivery, "freshness": freshness,
                "fetched_at_utc": fetched.isoformat()}


class GenuineService:
    def __init__(self, directory=MODEL_DIR, archive=None, *, load_regressor=True):
        self.archive = archive or ForecastArchive()
        for name, digest in APPROVED_ARTIFACTS.items():
            if name == "regressor.json" and not load_regressor:
                continue
            artifact = (directory / name).read_bytes()
            if name.endswith(".json"):
                artifact = artifact.replace(b"\r\n", b"\n")
            if hashlib.sha256(artifact).hexdigest() != digest:
                raise ValueError(f"Artifact digest differs from approved release: {name}")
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

    def _logistic_terms(self, records):
        scaler, logistic = (step[1] for step in self.model.classifier.steps)
        return scaler.transform(feature_matrix(records)) * logistic.coef_[0], float(logistic.intercept_[0])

    def score(self, records):
        terms, base = self._logistic_terms(records)
        slope, intercept = (self.model.calibration[key] for key in ("slope", "intercept"))
        # Use the same scalar reduction and sigmoid for each row, independent of
        # batch shape and the BLAS/SIMD paths selected by the host.
        scores = []
        for row in terms:
            scaled = slope * (base + math.fsum(row)) + intercept
            scores.append(1 / (1 + math.exp(-np.clip(scaled, -700, 700))))
        result = np.asarray(scores)
        if not np.isfinite(result).all() or ((result < 0) | (result > 1)).any():
            raise ForecastError(503, "prediction_unavailable", "The model returned invalid probabilities.")
        return result

    def result(self, city, day, lead, features, probability, origin, grid=None):
        initialized = timestamp(day)
        end = initialized + timedelta(days=lead)
        start = end - timedelta(days=1)
        now = self.archive.clock()
        window = "elapsed" if now >= end else "upcoming" if now < start else "in_progress"
        initialization_age = None
        if origin["mode"] == "current":
            initialization_age = int((now - initialized).total_seconds())
            fetched = datetime.fromisoformat(origin["fetched_at_utc"])
            retrieval_age = max(0, int((now - fetched).total_seconds()))
            origin = {**origin, "retrieval_age_seconds": retrieval_age,
                      "retrieval_freshness": "stale" if now - fetched > CACHE_TTL else "recent"}
        return {
            "city": city, "latitude": CITIES[city][0], "longitude": CITIES[city][1],
            "forecast_grid": {"latitude": grid[0], "longitude": grid[1]} if grid else None,
            "forecast_init_utc": initialized, "forecast_valid_utc": end,
            "initialization_age_seconds": initialization_age, "forecast_window_status": window,
            "accumulation_start_utc": start, "accumulation_end_utc": end,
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
        terms, base = self._logistic_terms(features)
        contributions = terms[0]
        return {
            "method": "LinearSHAP", "scale": "raw model log-odds before calibration",
            "background": "training feature mean",
            "base_value": base,
            "raw_model_output": base + math.fsum(contributions),
            "features": [{"name": key, "value": features[key], "contribution": float(value)}
                         for key, value in zip(FEATURES, contributions, strict=True)],
            "global_importance": self.explanation["global_importance"],
        }
