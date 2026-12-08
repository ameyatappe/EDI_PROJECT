"""
Non-destructive validation for the production Forecast Bust models.

Run from the project root:
    python scripts\validate_models.py

This script:
1. Reproduces the existing 2017-2019 internal holdout validation.
2. Evaluates the saved production model on the 2021-2023 dataset.
3. Recreates the three engineered features used by the training pipeline:
   - spatial_pressure_anomaly
   - rain_3day_accum
   - error_growth_index
4. Uses an existing OOS is_bust label when available. Otherwise it falls
   back to the same dynamic 90th-percentile rule used during training.
5. Does NOT retrain or overwrite any model artifact.

IMPORTANT:
The 2017-2019 result is an internal random holdout because that is how the
current production artifacts were trained. The 2021-2023 result is the
stronger unseen-period check. For a final scientific paper, the exact
production threshold policy should also be persisted/versioned.
"""

from pathlib import Path
import json
import warnings

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]

TRAIN_DATA = ROOT / "data_processed" / "india_forecast_error_matrix_2017_2019_augmented.parquet"
OOS_DATA = ROOT / "data_processed" / "india_forecast_error_matrix_2021_2023.parquet"

MODEL_DIR = ROOT / "backend" / "models"
if not MODEL_DIR.exists():
    MODEL_DIR = ROOT / "models"

CLASSIFIER_PATH = MODEL_DIR / "xgboost_bust_classifier.json"
REGRESSOR_PATH = MODEL_DIR / "xgboost_expected_error_regressor.json"
CALIBRATED_PATH = MODEL_DIR / "calibrated_classifier.pkl"

BASE_FEATURES = [
    "lead_time_days",
    "forecast_rain",
    "ensemble_spread",
    "pressure_zscore",
    "wind_speed_10m",
    "spatial_pressure_anomaly",
    "rain_3day_accum",
    "error_growth_index",
]


def print_header(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def dynamic_bust_label(df: pd.DataFrame) -> pd.Series:
    """Recreate the training pipeline's dynamic 90th-percentile bust label."""
    required = {"lead_time_days", "is_monsoon", "forecast_error"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing columns for dynamic bust labeling: {sorted(missing)}"
        )

    p90 = df.groupby(
        ["lead_time_days", "is_monsoon"]
    )["forecast_error"].transform(lambda x: x.quantile(0.90))

    return (df["forecast_error"] > p90).astype(int)


def get_model_features(model):
    """Read feature names stored in an XGBoost model."""
    names = getattr(model, "feature_names_in_", None)
    if names is not None:
        return [str(x) for x in names]

    try:
        names = model.get_booster().feature_names
        if names:
            return [str(x) for x in names]
    except Exception:
        pass

    return BASE_FEATURES


def derive_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recreate the same three engineered features used by
    scripts/06_advanced_feature_engineering.py.
    """
    df = df.copy()

    # Feature 1: spatial pressure anomaly.
    if "pressure_zscore" in df.columns:
        if "timestamp" in df.columns:
            daily_stats = df.groupby("timestamp")["pressure_zscore"].transform("mean")
        else:
            # Fallback only if timestamp is unavailable.
            daily_stats = df["pressure_zscore"].mean()

        df["spatial_pressure_anomaly"] = (
            df["pressure_zscore"] - daily_stats
        )

    # Feature 2: 3-day observed-rain accumulation.
    if "observed_rain" in df.columns:
        sort_cols = [
            c for c in ["latitude", "longitude", "timestamp", "lead_time_days"]
            if c in df.columns
        ]

        if sort_cols:
            df = df.sort_values(sort_cols)

        group_cols = [
            c for c in ["latitude", "longitude"]
            if c in df.columns
        ]

        if group_cols:
            df["rain_3day_accum"] = (
                df.groupby(group_cols)["observed_rain"]
                .transform(
                    lambda x: x.rolling(3, min_periods=1).sum()
                )
            )
        else:
            df["rain_3day_accum"] = (
                df["observed_rain"]
                .rolling(3, min_periods=1)
                .sum()
            )

    # Feature 3: ensemble spread × lead time.
    if {"ensemble_spread", "lead_time_days"}.issubset(df.columns):
        df["error_growth_index"] = (
            df["ensemble_spread"] * df["lead_time_days"]
        ).round(3)

    return df


def load_models():
    for path in [CLASSIFIER_PATH, REGRESSOR_PATH, CALIBRATED_PATH]:
        if not path.exists():
            raise FileNotFoundError(f"Model artifact not found: {path}")

    classifier = xgb.XGBClassifier()
    classifier.load_model(CLASSIFIER_PATH)

    regressor = xgb.XGBRegressor()
    regressor.load_model(REGRESSOR_PATH)

    calibrated = joblib.load(CALIBRATED_PATH)

    return classifier, regressor, calibrated


def evaluate_internal_holdout(classifier, regressor, calibrated):
    print_header("1. INTERNAL HOLDOUT VALIDATION — 2017-2019")

    if not TRAIN_DATA.exists():
        raise FileNotFoundError(f"Training dataset not found: {TRAIN_DATA}")

    df = pd.read_parquet(TRAIN_DATA).copy()
    df["is_bust_dynamic"] = dynamic_bust_label(df)

    model_features = get_model_features(classifier)
    missing = [c for c in model_features if c not in df.columns]

    if missing:
        raise ValueError(
            "Production classifier expects features missing from the training "
            f"dataset: {missing}"
        )

    X = df[model_features]
    y_class = df["is_bust_dynamic"]
    y_reg = df["forecast_error"]

    _, X_test, _, y_test_c, _, y_test_r = train_test_split(
        X,
        y_class,
        y_reg,
        test_size=0.20,
        random_state=42,
    )

    raw_prob = classifier.predict_proba(X_test)[:, 1]
    cal_prob = calibrated.predict_proba(X_test)[:, 1]
    class_pred = (cal_prob >= 0.50).astype(int)
    reg_pred = regressor.predict(X_test)

    cls = {
        "accuracy": float(accuracy_score(y_test_c, class_pred)),
        "precision": float(precision_score(y_test_c, class_pred, zero_division=0)),
        "recall": float(recall_score(y_test_c, class_pred, zero_division=0)),
        "f1": float(f1_score(y_test_c, class_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test_c, cal_prob)),
        "pr_auc": float(average_precision_score(y_test_c, cal_prob)),
        "brier": float(brier_score_loss(y_test_c, cal_prob)),
        "confusion_matrix": confusion_matrix(y_test_c, class_pred).tolist(),
    }

    reg = {
        "mae_mm": float(mean_absolute_error(y_test_r, reg_pred)),
        "rmse_mm": float(mean_squared_error(y_test_r, reg_pred) ** 0.5),
        "r2": float(r2_score(y_test_r, reg_pred)),
    }

    print(f"Dataset rows: {len(df):,}")
    print(f"Dataset columns: {len(df.columns)}")
    print(f"Model features ({len(model_features)}): {model_features}")
    print(f"Test rows: {len(X_test):,}")
    print(f"Test bust rate: {y_test_c.mean() * 100:.2f}%")

    print("\n--- CLASSIFIER: calibrated probability ---")
    print(f"Accuracy:          {cls['accuracy']:.4f}")
    print(f"Precision:         {cls['precision']:.4f}")
    print(f"Recall:            {cls['recall']:.4f}")
    print(f"F1:                {cls['f1']:.4f}")
    print(f"ROC-AUC:           {cls['roc_auc']:.4f}")
    print(f"PR-AUC:            {cls['pr_auc']:.4f}")
    print(f"Brier score:       {cls['brier']:.4f}")

    print("\nConfusion matrix [[TN, FP], [FN, TP]]:")
    print(np.array(cls["confusion_matrix"]))

    print("\nClassification report:")
    print(classification_report(
        y_test_c,
        class_pred,
        digits=4,
        zero_division=0,
    ))

    print("\n--- REGRESSOR: expected forecast error ---")
    print(f"MAE:               {reg['mae_mm']:.4f} mm")
    print(f"RMSE:              {reg['rmse_mm']:.4f} mm")
    print(f"R²:                {reg['r2']:.4f}")

    return {
        "rows": int(len(df)),
        "test_rows": int(len(X_test)),
        "features": model_features,
        "classification": cls,
        "regression": reg,
    }


def evaluate_oos(classifier, regressor, calibrated):
    print_header("2. UNSEEN-PERIOD OUT-OF-SAMPLE VALIDATION — 2021-2023")

    if not OOS_DATA.exists():
        print(f"OOS dataset not found: {OOS_DATA}")
        print("Skipping OOS evaluation.")
        return None

    df = pd.read_parquet(OOS_DATA).copy()

    print(f"Original OOS rows: {len(df):,}")
    print(f"Original OOS columns: {len(df.columns)}")

    # Recreate features missing from the raw OOS matrix.
    df = derive_engineered_features(df)

    model_features = get_model_features(classifier)
    missing_features = [c for c in model_features if c not in df.columns]

    if missing_features:
        print("\nStill missing required model features after feature engineering:")
        for feature in missing_features:
            print(f"  - {feature}")
        print("\nSkipping OOS evaluation.")
        return None

    # Prefer the dataset's existing bust label if it exists.
    if "is_bust" in df.columns:
        df["bust_target"] = pd.to_numeric(
            df["is_bust"],
            errors="coerce",
        )
        label_source = "existing is_bust column"
    elif "is_bust_dynamic" in df.columns:
        df["bust_target"] = pd.to_numeric(
            df["is_bust_dynamic"],
            errors="coerce",
        )
        label_source = "existing is_bust_dynamic column"
    else:
        df["bust_target"] = dynamic_bust_label(df)
        label_source = (
            "re-derived 90th-percentile label inside 2021-2023 "
            "(exploratory only)"
        )

    df = df.dropna(
        subset=model_features + ["forecast_error", "bust_target"]
    ).copy()

    df["bust_target"] = df["bust_target"].astype(int)

    X = df[model_features]
    y_class = df["bust_target"]
    y_reg = df["forecast_error"]

    # Production classifier probability.
    raw_prob = classifier.predict_proba(X)[:, 1]
    cal_prob = calibrated.predict_proba(X)[:, 1]

    raw_pred = (raw_prob >= 0.50).astype(int)
    cal_pred = (cal_prob >= 0.50).astype(int)

    reg_pred = regressor.predict(X)

    cls_raw = {
        "accuracy": float(accuracy_score(y_class, raw_pred)),
        "precision": float(precision_score(y_class, raw_pred, zero_division=0)),
        "recall": float(recall_score(y_class, raw_pred, zero_division=0)),
        "f1": float(f1_score(y_class, raw_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_class, raw_prob)),
        "pr_auc": float(average_precision_score(y_class, raw_prob)),
        "brier": float(brier_score_loss(y_class, raw_prob)),
    }

    cls_cal = {
        "accuracy": float(accuracy_score(y_class, cal_pred)),
        "precision": float(precision_score(y_class, cal_pred, zero_division=0)),
        "recall": float(recall_score(y_class, cal_pred, zero_division=0)),
        "f1": float(f1_score(y_class, cal_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_class, cal_prob)),
        "pr_auc": float(average_precision_score(y_class, cal_prob)),
        "brier": float(brier_score_loss(y_class, cal_prob)),
        "confusion_matrix": confusion_matrix(y_class, cal_pred).tolist(),
    }

    reg = {
        "mae_mm": float(mean_absolute_error(y_reg, reg_pred)),
        "rmse_mm": float(mean_squared_error(y_reg, reg_pred) ** 0.5),
        "r2": float(r2_score(y_reg, reg_pred)),
    }

    print(f"OOS rows evaluated: {len(df):,}")
    print(f"OOS bust rate: {y_class.mean() * 100:.2f}%")
    print(f"Label source: {label_source}")

    print("\nEngineered features available:")
    for feature in [
        "spatial_pressure_anomaly",
        "rain_3day_accum",
        "error_growth_index",
    ]:
        print(f"  {feature}: {'YES' if feature in df.columns else 'NO'}")

    print("\n--- RAW XGBOOST CLASSIFIER ---")
    print(f"Accuracy:          {cls_raw['accuracy']:.4f}")
    print(f"Precision:         {cls_raw['precision']:.4f}")
    print(f"Recall:            {cls_raw['recall']:.4f}")
    print(f"F1:                {cls_raw['f1']:.4f}")
    print(f"ROC-AUC:           {cls_raw['roc_auc']:.4f}")
    print(f"PR-AUC:            {cls_raw['pr_auc']:.4f}")
    print(f"Brier score:       {cls_raw['brier']:.4f}")

    print("\n--- CALIBRATED PRODUCTION PROBABILITY ---")
    print(f"Accuracy:          {cls_cal['accuracy']:.4f}")
    print(f"Precision:         {cls_cal['precision']:.4f}")
    print(f"Recall:            {cls_cal['recall']:.4f}")
    print(f"F1:                {cls_cal['f1']:.4f}")
    print(f"ROC-AUC:           {cls_cal['roc_auc']:.4f}")
    print(f"PR-AUC:            {cls_cal['pr_auc']:.4f}")
    print(f"Brier score:       {cls_cal['brier']:.4f}")

    print("\nConfusion matrix [[TN, FP], [FN, TP]]:")
    print(np.array(cls_cal["confusion_matrix"]))

    print("\n--- XGBOOST EXPECTED-ERROR REGRESSOR ---")
    print(f"MAE:               {reg['mae_mm']:.4f} mm")
    print(f"RMSE:              {reg['rmse_mm']:.4f} mm")
    print(f"R²:                {reg['r2']:.4f}")

    if label_source.startswith("re-derived"):
        print(
            "\nWARNING: The OOS bust labels were reconstructed from the "
            "2021-2023 dataset. These results are useful for engineering "
            "validation, but should not be presented as the final scientific "
            "benchmark until the production threshold policy is versioned."
        )
    else:
        print(
            "\nThis OOS evaluation uses the dataset's existing bust target, "
            "so it is a stronger unseen-period generalization check."
        )

    return {
        "rows": int(len(df)),
        "features": model_features,
        "label_source": label_source,
        "bust_rate": float(y_class.mean()),
        "raw_classifier": cls_raw,
        "calibrated_classifier": cls_cal,
        "regression": reg,
    }


def main():
    print_header("FORECAST BUST MODEL VALIDATION")
    print(f"Project root: {ROOT}")
    print(f"Model directory: {MODEL_DIR}")

    print("\nLoading saved production artifacts...")
    classifier, regressor, calibrated = load_models()
    print("Classifier JSON: loaded")
    print("Regressor JSON: loaded")
    print("Calibrated classifier PKL: loaded")
    print("No model has been retrained.")

    internal = evaluate_internal_holdout(
        classifier,
        regressor,
        calibrated,
    )

    oos = evaluate_oos(
        classifier,
        regressor,
        calibrated,
    )

    output = {
        "validation_type": "non_destructive",
        "internal_holdout": internal,
        "unseen_period_oos": oos,
        "model_directory": MODEL_DIR.relative_to(ROOT).as_posix(),
        "model_artifacts_modified": False,
    }

    out_path = ROOT / "model_validation_results.json"
    out_path.write_text(
        json.dumps(output, indent=2),
        encoding="utf-8",
    )

    print_header("VALIDATION COMPLETE")
    print(f"Results saved to: {out_path}")
    print("No model artifacts were modified.")


if __name__ == "__main__":
    main()
