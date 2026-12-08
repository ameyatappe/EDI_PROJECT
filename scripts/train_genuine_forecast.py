"""Train and evaluate the genuine forecast models on the frozen chronological splits."""
import argparse
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, average_precision_score, balanced_accuracy_score, brier_score_loss,
    confusion_matrix, f1_score, mean_absolute_error, precision_score, r2_score,
    recall_score, roc_auc_score, root_mean_squared_error,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from genuine_forecast import (
    BUST_MM, FEATURES, GenuineForecastModel, feature_matrix, probabilities, raw_scores,
)
from preprocess_historical import DATA, validate_matrix

VERSION = "genuine-ifs-era5-v1"
DEFAULT_OUTPUT = ROOT / "models" / VERSION
EXPECTED_HASH = "a8f5bf1c583b1da173b44c9ba7e5ba321d47436e0ef4c3fed3e55e075703c8c9"
EXPECTED_COUNTS = {"train": 16380, "validation": 3010, "test": 3220, "purged": 420}
COMMON = dict(random_state=42, n_jobs=2, tree_method="hist", device="cpu",
              learning_rate=0.05, min_child_weight=5, subsample=0.9, colsample_bytree=0.9)
CLASS_CONFIGS = ((2, 200), (3, 240), (4, 240))
REG_CONFIGS = ((2, 200), (3, 240))


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load_dataset():
    manifest = json.loads((DATA / "dataset_manifest.json").read_text(encoding="utf-8"))
    path = DATA / "forecast_era5_daily.parquet"
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != EXPECTED_HASH or digest != manifest["parquet_sha256"]:
        raise ValueError("Dataset SHA-256 does not match the approved artifact")
    if tuple(manifest["feature_columns"]) != FEATURES or manifest["recommended_bust_threshold_mm"] != BUST_MM:
        raise ValueError("Manifest does not match the approved feature and label contract")
    frame = pd.read_parquet(path)
    validate_matrix(frame)
    if (frame.split.value_counts().to_dict() != EXPECTED_COUNTS or
            len(frame) != 23030 or frame.forecast_init_utc.nunique() != 658 or
            not frame.groupby("forecast_init_utc").size().eq(35).all()):
        raise ValueError("Dataset counts differ from approved Phase 2B counts")
    return frame.loc[frame.split != "purged"].copy(), manifest


def validation_blocks(frame):
    init = frame.forecast_init_utc
    aug = pd.Timestamp("2025-08-01", tz="UTC")
    sep = pd.Timestamp("2025-09-01", tz="UTC")
    blocks = {
        "selection": frame[init + pd.Timedelta(days=7) <= aug],
        "calibration": frame[(init >= aug) & (init + pd.Timedelta(days=7) <= sep)],
        "threshold": frame[init >= sep],
    }
    earlier = None
    for part in blocks.values():
        if part.empty or (earlier is not None and earlier.accumulation_end_utc.max() > part.forecast_init_utc.min()):
            raise ValueError("Empty validation block or overlapping windows")
        earlier = part
    return blocks


def labels(frame):
    return (frame.absolute_rainfall_error_mm.to_numpy() > BUST_MM).astype(int)


def partition_info(frame):
    y = labels(frame)
    return {
        "rows": len(y), "cycles": int(frame.forecast_init_utc.nunique()),
        "first_init": frame.forecast_init_utc.min().isoformat(),
        "last_init": frame.forecast_init_utc.max().isoformat(),
        "positive_events": int(y.sum()), "prevalence": float(y.mean()),
        "cycles_with_positive_rows": int(frame.loc[y.astype(bool), "forecast_init_utc"].nunique()),
    }


def classification_metrics(y, prob, threshold):
    pred = prob >= threshold
    positive = int(y.sum())
    mixed = 0 < positive < len(y)
    flags = []
    if positive < 20:
        flags.append("fewer_than_20_positive_rows")
    if not mixed:
        flags.append("ranking_and_balanced_accuracy_undefined_single_class")
    if not pred.any():
        flags.append("precision_undefined_no_predicted_positives")
    return {
        "rows": len(y), "positive_events": positive, "prevalence": float(y.mean()),
        "precision": float(precision_score(y, pred)) if pred.any() else None,
        "recall": float(recall_score(y, pred)) if positive else None,
        "f1": float(f1_score(y, pred, zero_division=0)) if positive or pred.any() else None,
        "average_precision": float(average_precision_score(y, prob)) if mixed else None,
        "roc_auc": float(roc_auc_score(y, prob)) if mixed else None,
        "accuracy": float(accuracy_score(y, pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)) if mixed else None,
        "brier": float(brier_score_loss(y, prob)),
        "confusion_matrix_tn_fp_fn_tp": confusion_matrix(y, pred, labels=[0, 1]).ravel().tolist(),
        "flags": flags,
    }


def regression_metrics(reference, forecast, predicted_error):
    signed = reference - forecast
    corrected = np.maximum(0, forecast + predicted_error)
    flags = ["fewer_than_30_rows"] if len(signed) < 30 else []
    r2 = None if len(signed) < 2 or np.ptp(signed) == 0 else float(r2_score(signed, predicted_error))
    if r2 is None:
        flags.append("r2_undefined")
    return {
        "rows": len(signed),
        "mae_mm": float(mean_absolute_error(signed, predicted_error)),
        "rmse_mm": float(root_mean_squared_error(signed, predicted_error)),
        "mean_signed_bias_mm": float(np.mean(signed - predicted_error)),
        "r_squared": r2,
        "original_forecast_rainfall_mae_mm": float(mean_absolute_error(reference, forecast)),
        "corrected_rainfall_mae_mm": float(mean_absolute_error(reference, corrected)),
        "corrected_rainfall_mean_signed_bias_mm": float(np.mean(reference - corrected)),
        "flags": flags,
    }


def fit_models(train, selection):
    X, V = feature_matrix(train), feature_matrix(selection)
    y, vy = labels(train), labels(selection)
    rate = float(y.mean())
    weight = float((len(y) - y.sum()) / y.sum())
    logistic = make_pipeline(StandardScaler(), LogisticRegression(
        C=1.0, class_weight="balanced", max_iter=1000, random_state=42,
    ))
    logistic.fit(X, y)
    classifiers = {"logistic": ("logistic", logistic, {"C": 1.0, "class_weight": "balanced"})}
    for depth, trees in CLASS_CONFIGS:
        params = dict(COMMON, max_depth=depth, n_estimators=trees, scale_pos_weight=weight,
                      eval_metric="aucpr", objective="binary:logistic")
        name = f"xgb_depth{depth}_{trees}"
        model = xgb.XGBClassifier(**params)
        model.fit(X, y)
        classifiers[name] = ("xgboost", model, params)
    class_results = {
        name: classification_metrics(vy, model.predict_proba(V)[:, 1], 0.5)
        for name, (_, model, _) in classifiers.items()
    }
    for name, probability in (("historical_rate", rate), ("always_normal", 0.0)):
        class_results[name] = classification_metrics(vy, np.full(len(V), probability), 0.5)
    winner = max(classifiers, key=lambda name: (
        class_results[name]["average_precision"], -class_results[name]["brier"],
    ))
    signed = train.signed_rainfall_error_mm.to_numpy()
    mean_error = float(signed.mean())
    reference, forecast = selection.era5_rainfall_mm.to_numpy(), selection.forecast_rainfall_mm.to_numpy()
    regressors = {}
    reg_results = {
        name: regression_metrics(reference, forecast, np.full(len(V), value))
        for name, value in (("zero_error", 0.0), ("training_mean_error", mean_error))
    }
    for depth, trees in REG_CONFIGS:
        params = dict(COMMON, max_depth=depth, n_estimators=trees, objective="reg:squarederror")
        name = f"xgb_depth{depth}_{trees}"
        regressor = xgb.XGBRegressor(**params)
        regressor.fit(X, signed)
        regressors[name] = (regressor, params)
        reg_results[name] = regression_metrics(reference, forecast, regressor.predict(V))
    best_reg = min(regressors, key=lambda name: reg_results[name]["mae_mm"])
    reg_winner = min(reg_results, key=lambda name: reg_results[name]["mae_mm"])
    training_results = {
        "classification": {
            name: classification_metrics(y, model.predict_proba(X)[:, 1], 0.5)
            for name, (_, model, _) in classifiers.items()
        },
        "regression": {
            name: regression_metrics(train.era5_rainfall_mm.to_numpy(),
                                     train.forecast_rainfall_mm.to_numpy(), model.predict(X))
            for name, (model, _) in regressors.items()
        },
    }
    return (classifiers, winner, class_results, regressors, best_reg, reg_winner, reg_results,
            rate, mean_error, weight, training_results)


def fit_calibration(model, kind, frame):
    info = partition_info(frame)
    if info["positive_events"] < 30 or info["cycles_with_positive_rows"] < 10:
        return None, "insufficient positive rows or cycles for sigmoid fitting"
    score = raw_scores(model, kind, feature_matrix(frame)).reshape(-1, 1)
    sigmoid = LogisticRegression(C=1.0, random_state=42)
    sigmoid.fit(score, labels(frame))
    slope = float(sigmoid.coef_[0, 0])
    if slope <= 0:
        return None, "sigmoid was non-increasing"
    return {"method": "sigmoid", "input": "raw_log_odds_margin", "slope": slope,
            "intercept": float(sigmoid.intercept_[0])}, None


def select_threshold(y, prob):
    if not y.any() or y.all():
        raise ValueError("Decision-threshold block must contain both classes")
    # Pick F1 from a bounded grid. Resolve ties by precision and then larger threshold.
    candidates = [i / 100 for i in range(1, 100)]
    scores = []
    for threshold in candidates:
        metrics = classification_metrics(y, prob, threshold)
        scores.append((metrics["f1"] or 0, metrics["precision"] or 0, threshold))
    return max(scores)[2]


def explain(path, model, kind, frame, prediction=None, calibrated_probability=None):
    features = feature_matrix(frame)
    output = {"feature_order": list(FEATURES), "scale": (
        "raw log-odds margin before calibration" if prediction is not None else "signed error in mm"
    )}
    sample = features.sample(min(len(features), 512), random_state=42)
    if prediction is not None:
        category = np.char.add(labels(frame).astype(str), prediction.astype(int).astype(str))
        probabilities_for_examples = model.predict_proba(features)[:, 1]
        ids = [
            indices[np.argmin(np.abs(probabilities_for_examples[indices] -
                                    np.median(probabilities_for_examples[indices])))]
            for value in ("00", "01", "10", "11")
            if len(indices := np.flatnonzero(category == value))
        ]
    else:
        y_pred = model.predict(features)
        ids = [int(np.argmin(np.abs(y_pred - np.quantile(y_pred, p)))) for p in (0.1, 0.5, 0.9)]
    local = features.iloc[ids]
    combined = pd.concat([sample, local])
    if kind == "logistic":
        scaler, logistic = model.steps[0][1], model.steps[1][1]
        standardized = scaler.transform(combined)
        output["background"] = "training feature mean, represented by zero after standardization"
        try:
            import shap
            explainer = shap.LinearExplainer(logistic, np.zeros((1, len(FEATURES))))
            explanation = explainer(standardized)
            values = explanation.values
            base = float(explainer.expected_value)
            output.update(method="LinearSHAP", shap_version=shap.__version__)
        except Exception as error:
            values = standardized * logistic.coef_[0]
            base = float(logistic.intercept_[0])
            output.update(method="exact_linear_contributions",
                          explanation_error=f"{type(error).__name__}: {error}")
        expected = model.decision_function(combined)
    else:
        expected = model.get_booster().predict(xgb.DMatrix(combined), output_margin=True)
        try:
            import shap
            explainer = shap.TreeExplainer(model, feature_perturbation="tree_path_dependent")
            values = explainer.shap_values(combined, check_additivity=False)
            base = float(np.asarray(explainer.expected_value).item())
            output["method"] = "TreeSHAP"
            output["shap_version"] = shap.__version__
        except Exception as error:
            output.update(method="xgboost_gain", explanation_error=f"{type(error).__name__}: {error}",
                          global_importance=model.get_booster().get_score(importance_type="gain"),
                          local_examples=[])
            save_json(path, output)
            return output
    max_discrepancy = float(np.max(np.abs(base + values.sum(axis=1) - expected)))
    if not np.allclose(base + values.sum(axis=1), expected, rtol=1e-4, atol=3e-4):
        raise ValueError("Explanation contributions do not reconstruct model predictions")
    output["maximum_additivity_discrepancy"] = max_discrepancy
    output["global_sample_rows"] = len(sample)
    output["global_importance"] = dict(zip(FEATURES, np.abs(values[:len(sample)]).mean(axis=0).tolist(), strict=True))
    output["local_examples"] = []
    for i, row_position in enumerate(ids):
        row = frame.iloc[row_position]
        position = len(sample) + i
        entry = {
            "city": row.city, "lead_day": int(row.lead_day), "init_utc": row.forecast_init_utc.isoformat(),
            "base_value": base, "model_output": float(expected[position]),
            "features": dict(zip(FEATURES, local.iloc[i].tolist(), strict=True)),
            "contributions": dict(zip(FEATURES, values[position].tolist(), strict=True)),
        }
        if prediction is not None:
            entry.update(actual_bust=int(labels(frame)[row_position]), predicted_bust=bool(prediction[row_position]))
        if calibrated_probability is not None:
            entry["bust_probability"] = float(calibrated_probability[row_position])
        output["local_examples"].append(entry)
    save_json(path, output)
    return output


def evaluate(frame, model, kind, calibration, threshold, regressor, reg_winner, rate, mean_error):
    X = feature_matrix(frame)
    rain, ref = frame.forecast_rainfall_mm.to_numpy(), frame.era5_rainfall_mm.to_numpy()
    y = labels(frame)
    raw = probabilities(model, kind, X)
    prob = probabilities(model, kind, X, calibration)
    xgb_errors = regressor.predict(X)
    errors = xgb_errors if reg_winner.startswith("xgb") else np.full(
        len(X), 0.0 if reg_winner == "zero_error" else mean_error,
    )

    def score(indices):
        b, p = y[indices], prob[indices]
        return {
            "coverage": partition_info(frame.iloc[indices]),
            "classification": classification_metrics(b, p, threshold),
            "historical_rate_baseline": classification_metrics(b, np.full(len(b), rate), 0.5),
            "always_normal_baseline": classification_metrics(b, np.zeros(len(b)), 0.5),
            "regression": regression_metrics(ref[indices], rain[indices], errors[indices]),
            "xgboost_regression": regression_metrics(ref[indices], rain[indices], xgb_errors[indices]),
            "zero_error_baseline": regression_metrics(ref[indices], rain[indices], np.zeros(len(b))),
            "training_mean_error_baseline": regression_metrics(ref[indices], rain[indices], np.full(len(b), mean_error)),
            "raw_brier": float(brier_score_loss(b, raw[indices])),
        }

    return {
        "overall": score(np.arange(len(frame))),
        "by_city": {str(k): score(v) for k, v in frame.groupby("city").indices.items()},
        "by_lead_day": {str(k): score(v) for k, v in frame.groupby("lead_day").indices.items()},
    }, prob, errors


def run(directory):
    started = time.perf_counter()
    frame, manifest = load_dataset()
    train = frame[frame.split == "train"]
    validation = frame[frame.split == "validation"]
    blocks = validation_blocks(validation)
    print("Verified Phase 2B data. Fitting candidates on the training partition.", flush=True)
    training_started = time.perf_counter()
    (classifiers, winner, classification_val, regressors, best_reg, reg_winner, regression_val,
     rate, mean_error, weight, train_metrics) = fit_models(train, blocks["selection"])
    kind, classifier, class_params = classifiers[winner]
    regressor, reg_params = regressors[best_reg]
    calibration, reason = fit_calibration(classifier, kind, blocks["calibration"])
    decision_frame = blocks["threshold"]
    decision_X, decision_y = feature_matrix(decision_frame), labels(decision_frame)
    raw = probabilities(classifier, kind, decision_X)
    prob = probabilities(classifier, kind, decision_X, calibration)
    threshold = select_threshold(decision_y, prob)
    raw_threshold = select_threshold(decision_y, raw)
    metadata = {
        "model_version": VERSION, "created_utc": datetime.now(UTC).isoformat(),
        "dataset_sha256": EXPECTED_HASH, "dataset_snapshot": manifest,
        "features": list(FEATURES), "bust_absolute_error_strictly_greater_mm": BUST_MM,
        "signed_error_definition": "ERA5 reanalysis minus forecast rainfall in mm per 24 hours",
        "environment": {"python": sys.version.split()[0], "xgboost": xgb.__version__,
                        "scikit_learn": sklearn.__version__, "pandas": pd.__version__},
        "classification": {"name": winner, "kind": kind, "parameters": class_params,
                           "threshold": threshold, "comparison_raw_threshold": raw_threshold,
                           "calibration": calibration, "calibration_skip_reason": reason,
                           "training_historical_rate": rate, "xgboost_positive_weight": weight},
        "regression": {"name": reg_winner, "kind": "xgboost" if reg_winner == best_reg else "constant",
                       "xgboost_candidate": best_reg, "xgboost_parameters": reg_params,
                       "training_mean_signed_error_mm": mean_error,
                       "constant_signed_error_mm": mean_error if reg_winner == "training_mean_error" else 0.0},
    }
    if kind == "xgboost":
        classifier.save_model(directory / "classifier.json")
    else:
        joblib.dump(classifier, directory / "classifier.joblib")
    regressor.save_model(directory / "regressor.json")
    save_json(directory / "model_metadata.json", metadata)
    save_json(directory / "calibration.json", {"calibration": calibration, "threshold": threshold})
    training_seconds = time.perf_counter() - training_started
    print(f"Frozen before test: classifier={winner}, threshold={threshold}, regression={reg_winner}", flush=True)
    test = frame[frame.split == "test"]
    report, test_prob, test_err = evaluate(test, classifier, kind, calibration, threshold,
                                          regressor, reg_winner, rate, mean_error)
    test_X, test_y = feature_matrix(test), labels(test)
    test_raw = probabilities(classifier, kind, test_X)
    report["overall"]["raw_classifier_at_frozen_raw_threshold"] = classification_metrics(
        test_y, test_raw, raw_threshold,
    )
    explanations = {
        "classifier": explain(directory / "classifier_explanations.json", classifier, kind,
                              test, test_prob >= threshold, test_prob),
        "xgboost_regressor": explain(directory / "regressor_explanations.json", regressor, "xgboost", test),
    }
    loaded = GenuineForecastModel(directory)
    batch = loaded.predict(test_X.iloc[:35])
    if (not np.allclose(batch.bust_probability, test_prob[:35], rtol=0, atol=1e-8)
            or not np.allclose(batch.predicted_signed_error_mm, test_err[:35], rtol=0, atol=1e-8)
            or not batch.bust_probability.between(0, 1).all()
            or not np.isfinite(batch.predicted_signed_error_mm).all()):
        raise ValueError("Serialized predictions differ or are out of bounds")
    pd.testing.assert_frame_equal(batch, loaded.predict(test_X.iloc[:35]))
    np.testing.assert_allclose(loaded.predict(test_X.iloc[0].to_dict()).iloc[0].astype(float),
                               batch.iloc[0].astype(float), rtol=0, atol=1e-7)
    result = {
        "version": VERSION, "training_and_freeze_seconds": training_seconds,
        "pipeline_seconds": time.perf_counter() - started,
        "dataset_partitions": {name: partition_info(part) for name, part in
                               (("train", train), ("validation", validation), ("test", test))},
        "purged_rows_excluded": EXPECTED_COUNTS["purged"],
        "extra_validation_gap_rows_excluded": len(validation) - sum(map(len, blocks.values())),
        "validation_blocks": {name: partition_info(part) for name, part in blocks.items()},
        "candidate_configs": {"classification": {k: v[2] for k, v in classifiers.items()},
                              "regression": {k: v[1] for k, v in regressors.items()}},
        "training_metrics": train_metrics, "selection_classification": classification_val,
        "selection_regression": regression_val,
        "calibration_threshold_block": {
            "raw_brier": float(brier_score_loss(decision_y, raw)),
            "selected_probability_brier": float(brier_score_loss(decision_y, prob)),
            "metrics_at_frozen_threshold": classification_metrics(decision_y, prob, threshold),
        },
        "test": report,
        "explanation_methods": {key: value["method"] for key, value in explanations.items()},
        "artifact_smoke_checks": ["serialized predictions match", "probability bounds",
                                  "finite signed errors", "repeatable batch", "single matches batch"],
    }
    save_json(directory / "evaluation.json", result)
    print(json.dumps({"training_seconds": training_seconds, "pipeline_seconds": result["pipeline_seconds"],
                      "test_overall": report["overall"]}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise SystemExit(f"Output already exists: {output}")
    if output.parent != (ROOT / "models").resolve():
        raise SystemExit("Use a new directory immediately under models/")
    with tempfile.TemporaryDirectory(prefix=".genuine-build-", dir=output.parent) as staging:
        work = Path(staging) / "bundle"
        work.mkdir()
        run(work)
        work.rename(output)


if __name__ == "__main__":
    main()
