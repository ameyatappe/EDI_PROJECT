"""Run the predeclared Phase 9E comparison without opening the frozen holdout."""
from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
import psutil
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             f1_score, precision_score, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from backend.services.genuine import ForecastArchive, GenuineService
from genuine_forecast import BUST_MM, FEATURES, forecast_features
from scripts.acquire_historical import DATA, CITIES, dates
from scripts.preprocess_historical import make_record
from scripts.provider_validation import decode_json, forecast_batch, midnight, reference_batch
from scripts.research_forecast_data import CACHE, START, END, cache_path, jobs

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ("maximum_3h_rainfall_mm", "wet_hours", "maximum_humidity_pct", "pressure_range_hpa")
PREREGISTRATION = "2d43a63501fc272aa3a4796316c140264cca05ee063b0220b8c66aed37900932"
KEY = ["forecast_init_utc", "city", "lead_day"]


def extras(hourly, lead):
    stop = 24 * lead
    window = slice(stop - 23, stop + 1)
    rain = hourly["precipitation"][window]
    pressure = hourly["pressure_msl"][window]
    return dict(zip(EXTRA, (float(np.convolve(rain, np.ones(3), "valid").max()),
                            sum(r > 0.1 for r in rain),
                            max(hourly["relative_humidity_2m"][window]), max(pressure) - min(pressure))))


def enrich(dev):
    records, instability = [], []
    observed = set(dev[KEY].itertuples(index=False, name=None))
    for stamp in dev.forecast_init_utc.drop_duplicates().sort_values():
        day = stamp.date()
        current = DATA / "cache/forecast" / f"{day}_{day}.json"
        records_by_city = forecast_batch(decode_json(current.read_bytes()), day)
        for city, (hourly, _) in records_by_city.items():
            for lead in range(1, 8):
                if (stamp, city, lead) in observed:
                    records.append((stamp, city, lead, *extras(hourly, lead).values()))
        previous = day - timedelta(days=1)
        # Use only earlier issued cycles in the same developmental partition.
        if (stamp - pd.Timedelta(days=1), next(iter(CITIES)), 1) not in observed:
            continue
        prev_cache = DATA / "cache/forecast" / f"{previous}_{previous}.json"
        previous_by_city = forecast_batch(decode_json(prev_cache.read_bytes()), previous)
        for city, (hourly, _) in records_by_city.items():
            for lead in range(1, 7):
                end = lead * 24
                prior = previous_by_city[city][0]["precipitation"][end + 1:end + 25]
                now = hourly["precipitation"][end - 23:end + 1]
                instability.append((stamp, city, lead, abs(sum(prior) - sum(now))))
    enhanced = dev.merge(pd.DataFrame(records, columns=[*KEY, *EXTRA]), on=KEY, validate="one_to_one")
    assert len(enhanced) == len(dev)
    return enhanced, pd.DataFrame(instability, columns=[*KEY, "instability_mm"])


def fresh_sample():
    refs = {city: {} for city in CITIES}
    consumed, missing = {}, []
    records = []
    for kind, first, last in jobs():
        path = cache_path(kind, first, last)
        if not path.exists():
            missing.append(str(path.relative_to(CACHE)))
            continue
        raw = path.read_bytes()
        payload = decode_json(raw)
        consumed[str(path.relative_to(CACHE))] = hashlib.sha256(raw).hexdigest()
        if kind == "reference":
            for city, (hourly, grid) in reference_batch(payload, first, last).items():
                assert not refs[city].keys() & set(hourly["time"])
                refs[city].update(zip(hourly["time"], ((x, grid) for x in hourly["precipitation"]),
                                      strict=True))
            continue
        day_records = []
        for city, (hourly, grid) in forecast_batch(payload, first).items():
            for lead in range(1, 8):
                end = (midnight(first) + timedelta(days=lead)).replace(tzinfo=None).isoformat(timespec="minutes")
                if end not in refs[city]:
                    continue
                try:
                    row = make_record(city, midnight(first), lead, hourly, refs[city], grid, refs[city][end][1])
                except ValueError:
                    continue
                day_records.append({**row, **extras(hourly, lead)})
        if len(day_records) == 35:
            records.extend(day_records)
        else:
            missing.append(f"incomplete_pairing/{first}")
    frame = pd.DataFrame(records)
    if not frame.empty:
        assert not frame.duplicated(KEY).any()
        assert pd.Timestamp(START, tz="UTC") <= frame.forecast_init_utc.min()
    return frame, consumed, missing


def direction(frame):
    signed = frame.signed_rainfall_error_mm.to_numpy()
    return np.where(signed > BUST_MM, 1, np.where(signed < -BUST_MM, 2, 0))


def division(top, bottom):
    return float(top / bottom) if bottom else None


def metrics(frame, p, threshold):
    label = direction(frame)
    y = label > 0
    flag = p >= threshold
    tn, fp, fn, tp = (int(x) for x in confusion_matrix(y, flag, labels=[0, 1]).ravel())
    result = {
        "confusion_tn_fp_fn_tp": [tn, fp, fn, tp],
        "prevalence": float(y.mean()),
        "precision": division(tp, tp + fp),
        "recall": division(tp, tp + fn),
        "f1": f1_score(y, flag, zero_division=0),
        "average_precision": float(average_precision_score(y, p)) if y.any() else None,
        "roc_auc": float(roc_auc_score(y, p)) if y.any() and not y.all() else None,
        "brier": brier_score_loss(y, p),
        "false_positive_rate": division(fp, tn + fp),
        "directions": {key: [int((flag & (label == value)).sum()), int((label == value).sum())]
                       for key, value in (("under", 1), ("over", 2))},
        "calibration": [],
    }
    edges = [0, .025, .05, .1, .2, .4, .6, 1.00001]
    for lo, hi in zip(edges, edges[1:]):
        mask = (p >= lo) & (p < hi)
        if mask.any():
            result["calibration"].append([lo, min(hi, 1), int(mask.sum()), float(p[mask].mean()),
                                          float(y[mask].mean())])
    return result


def groups(frame, p, cutoff):
    def collect(key):
        rows = {}
        for group, indices in frame.groupby(key).indices.items():
            report = metrics(frame.iloc[indices], p[indices], cutoff)
            rows[str(group)] = {k: report[k] for k in
                                ("confusion_tn_fp_fn_tp", "recall", "directions", "brier")}
        return rows
    return {k: collect(k) for k in ("city", "lead_day", "month", "extreme_reference")}


def cutoff_on_development(y, p):
    # A finite grid and deterministic tie-breaking prevent searching the holdout.
    choices = [float(v) for v in np.arange(.02, .801, .01)]
    viable = [(f1_score(y, p >= v, zero_division=0), precision_score(y, p >= v, zero_division=0), v)
              for v in choices]
    return max([item for item in viable if item[1] >= .45] or viable)[2]


@dataclass
class Experiment:
    columns: tuple
    models: tuple
    calibrator: object = None

    def margin(self, frame):
        x = frame[list(self.columns)]
        margins = [model.decision_function(x) if hasattr(model, "decision_function")
                   else model.predict(x, output_margin=True) for model in self.models]
        return np.column_stack(margins)

    def predict(self, frame):
        return 1.0 - self.calibrator.predict_proba(self.margin(frame))[:, 0]


def logistic(c, weights=None):
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, class_weight=weights, max_iter=500))


def fit_candidates(train, calibration):
    configs = {
        "logistic": (FEATURES, logistic(1)),
        "balanced_logistic": (FEATURES, logistic(1, "balanced")),
        "weighted_regularized": (FEATURES, logistic(.03, {0: 1, 1: 4})),
        "light_xgboost": (FEATURES, XGBClassifier(n_estimators=120, max_depth=3, learning_rate=.07,
                                                 scale_pos_weight=4, tree_method="hist",
                                                 n_jobs=2, random_state=42)),
        "forecast_hourly_features": ((*FEATURES, *EXTRA), logistic(.15, {0: 1, 1: 4})),
        "rainfall_only_statistical": (("forecast_rainfall_mm",), logistic(1)),
    }
    y = direction(train)
    ycal = direction(calibration)
    results = {}
    for name, (columns, estimator) in configs.items():
        fit = estimator.fit(train[list(columns)], y > 0)
        exp = Experiment(columns, (fit,))
        exp.calibrator = LogisticRegression(C=1000).fit(exp.margin(calibration), ycal > 0)
        results[name] = exp
    # Separate direction heads feed a single multinomial calibrator. The
    # mutually exclusive probabilities sum to one, including the no-bust class.
    heads = tuple(logistic(.15, "balanced").fit(train[list(FEATURES)], y == d) for d in (1, 2))
    exp = Experiment(FEATURES, heads)
    exp.calibrator = LogisticRegression(C=1000).fit(exp.margin(calibration), ycal)
    results["directional_heads"] = exp
    return results


def cycle_intervals(frame, candidate, reference, cutoff, baseline_cutoff):
    event = direction(frame) > 0
    stats = []
    for indices in frame.groupby("forecast_init_utc").indices.values():
        is_event = event[indices]
        stats.append((sum(is_event), sum(is_event & (candidate[indices] >= cutoff)),
                      sum(is_event & (reference[indices] >= baseline_cutoff))))
    stats = np.array(stats)
    rng = np.random.default_rng(42)
    totals = stats[rng.integers(0, len(stats), (1000, len(stats)))].sum(axis=1)
    totals = totals[totals[:, 0] > 0]
    if not len(totals):
        return None
    ratios = totals[:, 1:] / totals[:, :1]
    return {name: np.quantile(values, [.025, .975]).tolist()
            for name, values in (("candidate_recall", ratios[:, 0]), ("approved_recall", ratios[:, 1]),
                                 ("paired_recall_difference", ratios[:, 0] - ratios[:, 1]))}


def summarize_shift(train, live):
    return {feature: {
        "dev_median": float(train[feature].median()),
        "sample_median": float(live[feature].median()),
        "outside_dev_1_99_percentiles": int(((live[feature] < train[feature].quantile(.01)) |
                                             (live[feature] > train[feature].quantile(.99))).sum()),
    } for feature in FEATURES}


def main():
    protocol = ROOT / "research/phase9e-protocol.md"
    assert hashlib.sha256(protocol.read_text(encoding="ascii").encode("ascii")).hexdigest() == PREREGISTRATION
    approved = GenuineService(archive=ForecastArchive(CACHE), load_regressor=False)
    path = DATA / "forecast_era5_daily.parquet"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == approved.model.metadata["dataset_sha256"]
    dev = pd.read_parquet(path, filters=[("split", "in", ["train", "validation"])])
    assert set(dev.split) == {"train", "validation"}
    dev, instability = enrich(dev)
    train = dev[dev.split.eq("train")]
    valid = dev[dev.split.eq("validation")]
    aug = pd.Timestamp("2025-08-01", tz="UTC")
    sept = pd.Timestamp("2025-09-01", tz="UTC")
    cycle_end = valid.forecast_init_utc + pd.Timedelta(days=7)
    select = valid[cycle_end.le(aug)]
    calibration = valid[valid.forecast_init_utc.ge(aug) & cycle_end.le(sept)]
    threshold = valid[valid.forecast_init_utc.ge(sept)]
    assert len(train) == 16380 and [len(x) for x in (select, calibration, threshold)] == [875, 875, 840]
    assert train.accumulation_end_utc.max() <= select.forecast_init_utc.min()
    assert select.accumulation_end_utc.max() <= calibration.forecast_init_utc.min()
    assert calibration.accumulation_end_utc.max() <= threshold.forecast_init_utc.min()
    def approved_score(frame):
        return approved.score(frame[list(FEATURES)].to_dict("records"))

    experiments = fit_candidates(train, calibration)
    approved_threshold = approved_score(threshold)
    selection = {name: float(average_precision_score(direction(select) > 0, exp.margin(select)[:, 0]))
                 for name, exp in experiments.items() if len(exp.models) == 1}
    # July scores cannot use the later August calibrator. Sum the two uncalibrated
    # directional sigmoid scores only for family ranking, not as a probability.
    margins = experiments["directional_heads"].margin(select)
    selection["directional_heads"] = float(average_precision_score(
        direction(select) > 0, (1 / (1 + np.exp(-margins))).sum(axis=1)))
    selected = max(selection, key=selection.get)
    predictors = {name: exp.predict for name, exp in experiments.items()}
    predictors["approved"] = predictors["approved_retuned"] = approved_score
    rate = float((direction(train) > 0).mean())
    predictors["training_climatology"] = lambda frame: np.full(len(frame), rate)
    cutoffs = {name: cutoff_on_development(direction(threshold) > 0, predict(threshold))
               for name, predict in predictors.items()}
    cutoffs["approved"] = cutoffs["training_climatology"] = approved.model.threshold
    phase = {"protocol_sha256": PREREGISTRATION, "selected": selected, "thresholds": cutoffs,
             "selection_average_precision": selection}
    print("Frozen before independent verification", json.dumps(phase), flush=True)

    # Independent cache is opened only after development selection and threshold freeze.
    fresh, consumed, missing = fresh_sample()
    result = {**phase, "independent_files": consumed, "missing": missing,
              "fresh_cycles": int(fresh.forecast_init_utc.nunique()) if len(fresh) else 0,
              "fresh_rows": len(fresh),
              "development_threshold_block": {name: metrics(threshold, predictor(threshold), cutoffs[name])
                                              for name, predictor in predictors.items()}}
    d = threshold.assign(month=threshold.forecast_init_utc.dt.month,
                         extreme_reference=threshold.era5_rainfall_mm.ge(50))
    result["development_threshold_approved_subgroups"] = groups(d, approved_threshold, cutoffs["approved"])
    monsoon = valid.assign(month=valid.forecast_init_utc.dt.month,
                           extreme_reference=valid.era5_rainfall_mm.ge(50))
    result["development_monsoon_approved_subgroups"] = groups(
        monsoon, approved_score(monsoon), cutoffs["approved"])
    result["development_prevalence"] = {key: float((direction(rows) > 0).mean()) for key, rows in
                                         (("train", train), ("selection", select),
                                          ("calibration", calibration), ("threshold", threshold))}
    diagnostic = valid.copy()
    diagnostic["direction"] = direction(diagnostic)
    result["validation_signed_errors"] = {
        str(d): {"count": len(g), "median_signed_mm": float(g.signed_rainfall_error_mm.median()),
                 "median_forecast_mm": float(g.forecast_rainfall_mm.median()),
                 "median_reference_mm": float(g.era5_rainfall_mm.median())}
        for d, g in diagnostic.groupby("direction")
    }
    overlap = instability.merge(diagnostic[KEY + ["direction"]], on=KEY)
    result["validation_instability_leads_1_to_6"] = {
        str(d): [len(g), float(g.instability_mm.median())] for d, g in overlap.groupby("direction")
    }
    if len(fresh):
        results = {name: predictor(fresh) for name, predictor in predictors.items()}
        result["independent"] = {name: metrics(fresh, p, cutoffs[name]) for name, p in results.items()}
        f = fresh.assign(month=fresh.forecast_init_utc.dt.month,
                         extreme_reference=fresh.era5_rainfall_mm.ge(50))
        result["independent_subgroups"] = {name: groups(f, results[name], cutoffs[name])
                                            for name in ("approved", selected)}
        result["cycle_bootstrap_95"] = cycle_intervals(
            fresh, results[selected], results["approved"], cutoffs[selected], cutoffs["approved"])
        result["independent_feature_shift"] = summarize_shift(train, fresh)
        c = result["independent"][selected]
        counts = c["directions"]
        interval = result["cycle_bootstrap_95"]
        checks = {
            "coverage": result["fresh_cycles"] >= 50 and sum(x[1] for x in counts.values()) >= 20
                        and all(x[1] >= 10 for x in counts.values()),
            "recall": (c["recall"] or 0) >= .65, "precision": (c["precision"] or 0) >= .45,
            "f1": c["f1"] > .53, "auc": (c["roc_auc"] or 0) > .95,
            "under": (division(*counts["under"]) or 0) >= .50,
            "over": (division(*counts["over"]) or 0) >= .65,
            "brier": c["brier"] <= result["independent"]["approved"]["brier"],
            "paired_improvement": interval is not None and interval["paired_recall_difference"][0] > 0,
        }
        result["scientific_promotion_checks"] = checks

    result["costs"] = {}
    for name in ("approved", selected):
        a = BytesIO()
        if name == "approved":
            joblib.dump(approved.model.classifier, a)
        else:
            joblib.dump(experiments[name], a)
        sample = threshold.iloc[:1]
        start = perf_counter()
        for _ in range(75):
            predictors[name](sample)
        result["costs"][name] = {"serialized_bytes": len(a.getvalue()),
                                  "single_row_mean_ms": (perf_counter() - start) * 1000 / 75}
    sample_path = CACHE / "live-sample.json"
    if sample_path.exists():
        sample = json.loads(sample_path.read_bytes())
        day = date.fromisoformat(sample["init"])
        records = forecast_batch(sample["response"], day)
        live = pd.DataFrame([forecast_features(hourly, midnight(day), lead)
                             for hourly, _ in records.values() for lead in range(1, 8)])
        result["live_diagnostic"] = {
            "init": str(day), "fetched_at_utc": sample["fetched_at"], "rows": len(live),
            "training_quantile_comparison": summarize_shift(train, live),
        }
    memory = psutil.Process().memory_info()
    result["research_peak_mib"] = getattr(memory, "peak_wset", memory.rss) / 1048576
    (ROOT / "research/phase9e-results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n",
                                                       encoding="utf-8")
    print("Independent results", json.dumps(result.get("independent", {}), separators=(",", ":"))[:120],
          "rows", result["fresh_rows"], "checks", result.get("scientific_promotion_checks"), flush=True)


if __name__ == "__main__":
    main()
