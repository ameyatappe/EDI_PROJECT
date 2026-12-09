"""Feature and inference contract for the genuine deterministic forecast models."""
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
from statistics import mean

import joblib
import numpy as np
import pandas as pd

FEATURES = (
    "lead_day", "valid_month", "valid_day_of_year", "forecast_rainfall_mm",
    "forecast_temperature_mean_c", "forecast_temperature_min_c",
    "forecast_temperature_max_c", "forecast_humidity_mean_pct",
    "forecast_msl_pressure_mean_hpa", "forecast_wind_mean_ms",
    "forecast_wind_max_ms", "forecast_cloud_mean_pct",
)
BUST_MM = 20.0


def forecast_features(hourly, initialization, lead):
    """Summarize one issued forecast's +1..+24, ..., +145..+168 hour windows."""
    if not isinstance(initialization, datetime) or initialization.utcoffset() != timedelta(0):
        raise ValueError("Initialization must be an aware UTC timestamp")
    if any((initialization.hour, initialization.minute, initialization.second,
            initialization.microsecond)) or lead not in range(1, 8):
        raise ValueError("Expected a 00:00 UTC initialization and lead day 1–7")
    stop = 24 * lead
    hours = slice(stop - 23, stop + 1)
    expected = [
        (initialization + timedelta(hours=i)).replace(tzinfo=None).isoformat(timespec="minutes")
        for i in range(stop - 23, stop + 1)
    ]
    if list(hourly["time"][hours]) != expected:
        raise ValueError("Missing or misaligned forecast hours")
    rain, temp, humidity, pressure, wind, cloud = (
        hourly[name][hours] for name in (
            "precipitation", "temperature_2m", "relative_humidity_2m", "pressure_msl",
            "wind_speed_10m", "cloud_cover",
        )
    )
    if any(len(series) != 24 or any(v is None or not math.isfinite(v) for v in series)
           for series in (rain, temp, humidity, pressure, wind, cloud)) or min(rain) < 0:
        raise ValueError("Incomplete or invalid forecast measurements")
    valid = initialization + timedelta(days=lead)
    return dict(zip(FEATURES, (
        lead, valid.month, valid.timetuple().tm_yday, math.fsum(rain),
        mean(temp), min(temp), max(temp), mean(humidity), mean(pressure), mean(wind),
        max(wind), mean(cloud),
    ), strict=True))


def feature_matrix(records):
    if isinstance(records, dict):
        records = [records]
    frame = pd.DataFrame(records).loc[:, FEATURES].astype("float64")
    if frame.empty or not np.isfinite(frame.to_numpy()).all():
        raise ValueError("Expected nonempty, finite forecast features")
    return frame


def raw_scores(model, kind, features):
    if kind == "xgboost":
        return model.predict(features, output_margin=True)
    return model.decision_function(features)


def probabilities(model, kind, features, calibration=None):
    if calibration is None:
        return model.predict_proba(features)[:, 1]
    score = raw_scores(model, kind, features).astype("float64")
    z = np.clip(calibration["slope"] * score + calibration["intercept"], -700, 700)
    return 1 / (1 + np.exp(-z))


class GenuineForecastModel:
    """Load local, trusted Phase 3 artifacts and apply the frozen decisions."""

    def __init__(self, directory, *, load_regressor=True):
        directory = Path(directory)
        self.metadata = json.loads((directory / "model_metadata.json").read_text(encoding="utf-8"))
        if (tuple(self.metadata["features"]) != FEATURES or
                self.metadata["bust_absolute_error_strictly_greater_mm"] != BUST_MM):
            raise ValueError("Model artifact contract differs from the inference contract")
        classification = self.metadata["classification"]
        self.kind = classification["kind"]
        self.calibration = classification["calibration"]
        self.threshold = classification["threshold"]
        if self.kind == "xgboost":
            from xgboost import XGBClassifier

            self.classifier = XGBClassifier(n_jobs=2)
            self.classifier.load_model(directory / "classifier.json")
            names = self.classifier.get_booster().feature_names
        else:
            self.classifier = joblib.load(directory / "classifier.joblib")
            names = self.classifier.feature_names_in_
        self.regression = self.metadata["regression"]
        self.regressor = None
        if tuple(names) != FEATURES:
            raise ValueError("Serialized classifier feature order differs from the inference contract")
        if load_regressor:
            from xgboost import XGBRegressor

            self.regressor = XGBRegressor(n_jobs=2)
            self.regressor.load_model(directory / "regressor.json")
            if tuple(self.regressor.get_booster().feature_names) != FEATURES:
                raise ValueError("Serialized regressor feature order differs from the inference contract")

    def predict(self, records):
        features = feature_matrix(records)
        prob = probabilities(self.classifier, self.kind, features, self.calibration)
        if self.regression["kind"] == "xgboost":
            if self.regressor is None:
                raise RuntimeError("The experimental regressor was not loaded")
            error = self.regressor.predict(features)
        else:
            error = np.full(len(features), self.regression["constant_signed_error_mm"])
        return pd.DataFrame({
            "bust_probability": prob,
            "is_bust": prob >= self.threshold,
            "predicted_signed_error_mm": error,
        }, index=features.index)
