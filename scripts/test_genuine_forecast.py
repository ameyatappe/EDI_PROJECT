"""Verify the Phase 3 bundle against real cached forecasts and frozen data."""
import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from train_genuine_forecast import (
    BUST_MM, DEFAULT_OUTPUT, FEATURES, GenuineForecastModel, EXPECTED_COUNTS,
    feature_matrix, labels, load_dataset, validation_blocks,
)
from acquire_historical import FIRST
from genuine_forecast import forecast_features
from preprocess_historical import load_cache, midnight


class GenuineForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame, cls.manifest = load_dataset()
        cls.model = GenuineForecastModel(DEFAULT_OUTPUT)
        cls.report = json.loads((DEFAULT_OUTPUT / "evaluation.json").read_text(encoding="utf-8"))

    def test_only_approved_partitions_and_chronological_blocks(self):
        self.assertEqual(self.frame.split.value_counts().to_dict(),
                         {k: v for k, v in EXPECTED_COUNTS.items() if k != "purged"})
        self.assertEqual(self.report["purged_rows_excluded"], 420)
        blocks = list(validation_blocks(self.frame[self.frame.split == "validation"]).values())
        for earlier, later in zip(blocks, blocks[1:]):
            self.assertLessEqual(earlier.accumulation_end_utc.max(), later.forecast_init_utc.min())
        self.assertLessEqual(blocks[-1].accumulation_end_utc.max(),
                             self.frame.loc[self.frame.split == "test", "forecast_init_utc"].min())

    def test_strict_target_boundary(self):
        data = pd.DataFrame({"absolute_rainfall_error_mm": [19.9, BUST_MM, 20.1]})
        np.testing.assert_array_equal(labels(data), [0, 0, 1])

    def test_exact_feature_order_and_verification_values_excluded(self):
        row = self.frame.iloc[0].to_dict()
        reversed_inputs = dict(reversed(list(row.items())))
        poisoned = reversed_inputs | {"signed_rainfall_error_mm": 9999, "era5_rainfall_mm": -999,
                                      "absolute_rainfall_error_mm": 10000}
        self.assertEqual(tuple(feature_matrix(poisoned).columns), FEATURES)
        pd.testing.assert_frame_equal(feature_matrix(poisoned), feature_matrix(row))
        pd.testing.assert_frame_equal(self.model.predict(poisoned), self.model.predict(row))

    def test_rebuild_features_from_real_issued_forecast(self):
        hourly = load_cache("forecast", FIRST, FIRST)[0]["hourly"]
        for lead in range(1, 8):
            features = forecast_features(hourly, midnight(FIRST), lead)
            expected = self.frame[(self.frame.city == "Pune") &
                                  (self.frame.forecast_init_utc == midnight(FIRST)) &
                                  (self.frame.lead_day == lead)]
            np.testing.assert_allclose(feature_matrix(features), feature_matrix(expected), rtol=0, atol=1e-10)

    def test_serialization_bounds_repeatability_and_single_vs_batch(self):
        records = self.frame[self.frame.split == "test"].iloc[:35]
        another = GenuineForecastModel(DEFAULT_OUTPUT)
        batch = self.model.predict(records)
        self.assertTrue(batch.bust_probability.between(0, 1).all())
        self.assertTrue(np.isfinite(batch.predicted_signed_error_mm).all())
        pd.testing.assert_frame_equal(batch, another.predict(records))
        pd.testing.assert_series_equal(batch.iloc[0], another.predict(records.iloc[0].to_dict()).iloc[0],
                                       check_names=False, atol=1e-7, rtol=0)

    def test_explanation_feature_order_and_additivity(self):
        for name in ("classifier", "regressor"):
            path = Path(DEFAULT_OUTPUT) / f"{name}_explanations.json"
            explanation = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(tuple(explanation["feature_order"]), FEATURES)
            if explanation["method"] == "xgboost_gain":
                self.assertTrue(set(explanation["global_importance"]).issubset(FEATURES))
                continue
            self.assertTrue(explanation["local_examples"])
            for item in explanation["local_examples"]:
                self.assertEqual(tuple(item["contributions"]), FEATURES)
                self.assertAlmostEqual(item["base_value"] + sum(item["contributions"].values()),
                                       item["model_output"], delta=0.0003)


if __name__ == "__main__":
    unittest.main()
