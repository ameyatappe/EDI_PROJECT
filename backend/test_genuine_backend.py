"""API contract tests using the approved bundle and genuine Phase 2B cache."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import URLError

from fastapi.testclient import TestClient
import numpy as np

from backend.main import create_app
from backend.services.genuine import (
    MODEL_DIR, REPLAY_DATE, ForecastArchive, probability_fields, timestamp,
)
from genuine_forecast import FEATURES, forecast_features


class GenuineBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = TestClient(cls.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_health_is_unique_and_reports_approved_bundle(self):
        routes = [route for route in self.app.routes if getattr(route, "path", None) == "/api/health"]
        self.assertEqual(len(routes), 1)
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["model_version"], "genuine-ifs-era5-v1")
        self.assertEqual(health.json()["forecast_mode"], "offline")
        self.assertTrue(health.json()["historical_dataset_ready"])
        self.assertEqual(self.client.get("/legacy/api/health").status_code, 404)

    def test_missing_and_corrupt_models_fail_closed(self):
        for corrupt in (False, True):
            with self.subTest(corrupt=corrupt), TemporaryDirectory() as temp:
                bundle = Path(temp)
                if corrupt:
                    (bundle / "model_metadata.json").write_bytes(
                        (MODEL_DIR / "model_metadata.json").read_bytes())
                    (bundle / "classifier.joblib").write_bytes(b"invalid classifier artifact")
                with TestClient(create_app(model_directory=bundle)) as client:
                    self.assertEqual(client.get("/api/health").status_code, 503)
                    result = client.post("/api/predict", json={"city": "Pune", "lead_day": 1})
                    self.assertEqual(result.status_code, 503)
                    self.assertEqual(result.json()["detail"]["code"], "model_unavailable")

    def test_seven_days_dashboard_map_and_invalid_requests(self):
        with patch("backend.services.genuine.urlopen") as network:
            result = self.client.get("/api/forecast/Mumbai")
            self.assertEqual(result.status_code, 200)
            rows = result.json()["results"]
            self.assertEqual([r["lead_day"] for r in rows], list(range(1, 8)))
            self.assertEqual(rows[-1]["forecast_valid_utc"][:10], str(REPLAY_DATE + timedelta(days=7)))
            self.assertTrue(all(r["data_origin"]["delivery"] == "historical_cache" for r in rows))
            self.assertEqual(self.client.get("/api/dashboard").json()["count"], 5)
            self.assertEqual(len(self.client.get("/api/bust-map?lead_day=7").json()["features"]), 5)
            self.assertEqual(self.client.get("/api/dashboard?mode=current").status_code, 503)
            self.assertEqual(self.client.get("/api/forecast/Kolkata").status_code, 422)
            self.assertEqual(self.client.get("/api/bust-map?min_lat=95").status_code, 422)
            self.assertEqual(self.client.get("/api/dashboard?init=2000-01-01").status_code, 404)
            network.assert_not_called()

    def test_batch_and_single_calibrated_prediction(self):
        points = [{"city": "Mumbai", "lead_day": 1}, {"city": "Pune", "lead_day": 7}]
        batch = self.client.post("/api/predict-batch", json={"points": points}).json()["results"]
        one = self.client.post("/api/predict", json=points[0]).json()
        self.assertEqual(batch[0], one)
        self.assertEqual(one["is_bust"], one["bust_probability"] >= 0.20)
        self.assertEqual(one["probability_threshold"], 0.20)
        self.assertNotIn("corrected_rainfall_mm", one)
        actual = self.client.get("/api/explain/Mumbai").json()["explanation"]
        calibrator = self.app.state.genuine_service.model.calibration
        raw = actual["raw_model_output"]
        expected = 1 / (1 + np.exp(-(calibrator["slope"] * raw + calibrator["intercept"])))
        self.assertAlmostEqual(one["bust_probability"], expected, places=13)
        self.assertAlmostEqual(actual["base_value"] + sum(
            f["contribution"] for f in actual["features"]), raw, places=12)
        self.assertEqual(tuple(f["name"] for f in actual["features"]), FEATURES)
        self.assertTrue(actual["global_importance"])
        self.assertTrue(probability_fields(0.20, 0.20)["is_bust"])
        self.assertFalse(probability_fields(np.nextafter(0.20, 0.0), 0.20)["is_bust"])

    def test_explicit_feature_schema_and_reconstruction(self):
        archive = self.app.state.genuine_service.archive
        _, records, _ = archive.get("replay", REPLAY_DATE)
        features = forecast_features(records["Pune"][0], timestamp(REPLAY_DATE), 3)
        point = {"city": "Pune", "lead_day": 3, "init": str(REPLAY_DATE), "features": features}
        row = self.client.post("/api/predict", json=point)
        self.assertEqual(row.status_code, 200)
        self.assertEqual(row.json()["data_origin"]["mode"], "caller_supplied")
        replay = self.client.post("/api/predict", json={"city": "Pune", "lead_day": 3}).json()
        self.assertEqual(row.json()["bust_probability"], replay["bust_probability"])
        self.assertEqual(replay["weather"], {
            "temperature_mean_c": features["forecast_temperature_mean_c"],
            "temperature_min_c": features["forecast_temperature_min_c"],
            "temperature_max_c": features["forecast_temperature_max_c"],
            "humidity_mean_pct": features["forecast_humidity_mean_pct"],
            "wind_mean_ms": features["forecast_wind_mean_ms"],
            "wind_max_ms": features["forecast_wind_max_ms"],
            "cloud_mean_pct": features["forecast_cloud_mean_pct"],
        })
        for bad in ({}, {"latitude": 95}, {**point, "features": {}},
                    {**point, "features": None},
                    {**point, "init": "9999-12-31"},
                    {**point, "features": {**features, "lead_day": 2}},
                    {**point, "features": {**features, "era5_rainfall_mm": 10}}):
            self.assertEqual(self.client.post("/api/predict", json=bad).status_code, 422)
        nonfinite = {**point, "features": {**features, "forecast_rainfall_mm": float("nan")}}
        self.assertEqual(self.client.post("/api/predict", content=json.dumps(nonfinite),
                                         headers={"Content-Type": "application/json"}).status_code, 422)
        self.assertEqual(self.client.post("/api/predict-batch", json={"points": []}).status_code, 422)

    def test_history_exact_filters_and_benchmark_provenance(self):
        response = self.client.get(f"/api/history?city=Pune&init={REPLAY_DATE}&lead_day=7")
        self.assertEqual(response.status_code, 200)
        row, = response.json()["results"]
        self.assertEqual((row["city"], row["lead_day"]), ("Pune", 7))
        self.assertTrue(row["retrospective_prediction"])
        self.assertEqual(row["data_origin"]["mode"], "retrospective")
        self.assertAlmostEqual(row["signed_rainfall_error_mm"],
                               row["era5_rainfall_mm"] - row["forecast_rainfall_mm"])
        self.assertEqual(row["actual_bust"], row["absolute_rainfall_error_mm"] > 20)
        self.assertEqual(self.client.get("/api/history?city=Pune&init=2000-01-01").json()["results"], [])
        benchmark = self.client.get("/api/benchmarks").json()
        self.assertEqual(benchmark["test"]["overall"]["coverage"]["rows"], 3220)
        self.assertIn("Chennai", benchmark["test"]["by_city"])
        self.assertEqual(set(benchmark["test"]["by_lead_day"]), {str(n) for n in range(1, 8)})

    def test_current_cache_and_explicit_failure_without_synthetic_fallback(self):
        clock = lambda: datetime.combine(REPLAY_DATE, datetime.min.time(), tzinfo=UTC) + timedelta(hours=12)
        real_payload = json.loads(self.app.state.genuine_service.archive.replay_path(REPLAY_DATE).read_bytes())
        with TemporaryDirectory() as temp:
            archive = ForecastArchive(Path(temp), offline=False, clock=clock)
            with TestClient(create_app(archive=archive)) as client:
                with patch("backend.services.genuine.urlopen", side_effect=URLError("test outage")), patch(
                    "backend.services.genuine.sleep"
                ):
                    response = client.get("/api/dashboard")
                    self.assertEqual(response.status_code, 503)
                    self.assertNotIn("results", response.json())
                    archive._write_cache(REPLAY_DATE, real_payload, clock() - timedelta(hours=1))
                    fallback = client.get("/api/dashboard").json()
                    self.assertEqual(fallback["count"], 5)
                    self.assertTrue(all(r["data_origin"]["delivery"] == "cache_fallback"
                                        for r in fallback["results"]))
                    self.assertTrue(all(r["data_origin"]["freshness"] == "stale"
                                        for r in fallback["results"]))
                    missing_cycle = REPLAY_DATE - timedelta(days=1)
                    self.assertEqual(client.get(f"/api/dashboard?init={missing_cycle}").status_code, 503)
            with patch("backend.services.genuine.urlopen") as upstream:
                handle = upstream.return_value.__enter__.return_value
                handle.read.return_value = json.dumps(real_payload).encode()
                self.assertEqual(archive.get("current")[2]["delivery"], "upstream")
                self.assertEqual(archive.get("current")[2]["delivery"], "cache")
                upstream.assert_called_once()


if __name__ == "__main__":
    unittest.main()
