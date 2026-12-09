"""Targeted checks using genuine cached pilot responses and boundary cases."""
from datetime import date, timedelta
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from acquire_historical import Acquisition, FIRST, jobs, request_details
from preprocess_historical import (
    FEATURES, TARGET_COLUMNS, TEST_START, VALIDATION_START, build, city_responses,
    load_cache, make_record, midnight, partition, reference_index, validate_values,
)
from provider_validation import forecast_hourly, hourly_values


class HistoricalPreprocessingTests(unittest.TestCase):
    def test_requests_pin_product_cycle_units_and_batch_size(self):
        endpoint, params = request_details("forecast", FIRST, FIRST)
        self.assertIn("single-runs-api", endpoint)
        self.assertEqual(params["run"], "2024-03-14T00:00")
        self.assertEqual(params["models"], "ecmwf_ifs")
        self.assertEqual(len(params["latitude"].split(",")), 5)
        self.assertEqual(params["wind_speed_unit"], "ms")
        batches = [(start, end) for kind, start, end in jobs(FIRST) if kind == "reference"]
        self.assertEqual(batches[-1][1], date(2026, 1, 7))
        self.assertTrue(all(right[0] - left[1] == timedelta(days=1)
                            for left, right in zip(batches, batches[1:])))

    def test_boundary_purges_whole_cycles(self):
        for boundary, earlier, later in ((VALIDATION_START, "train", "validation"),
                                         (TEST_START, "validation", "test")):
            self.assertEqual(partition(midnight(boundary - timedelta(days=7))), earlier)
            for days in range(1, 7):
                self.assertEqual(partition(midnight(boundary - timedelta(days=days))), "purged")
            self.assertEqual(partition(midnight(boundary)), later)

    def test_acquisition_resumes_without_requesting_cached_cycle(self):
        if load_cache("forecast", FIRST, FIRST) is None:
            self.skipTest("requires the first downloaded forecast batch")
        with patch("acquire_historical.urlopen") as network:
            self.assertEqual(Acquisition(FIRST).fetch(("forecast", FIRST, FIRST)), "cached")
            network.assert_not_called()

    def test_feature_allowlist_excludes_verification(self):
        self.assertTrue(set(FEATURES).isdisjoint(TARGET_COLUMNS))
        self.assertFalse(any("era5" in name or "error" in name for name in FEATURES))

    def test_missing_and_negative_rainfall_are_rejected(self):
        for rejected in ([None], [float("nan")], [float("inf")], [-0.1]):
            with self.subTest(rejected=rejected), self.assertRaises(ValueError):
                validate_values(rejected, field="precipitation")

    def test_genuine_day_one_and_day_seven_windows(self):
        forecasts = load_cache("forecast", FIRST, FIRST)
        refs = load_cache("reference", FIRST, FIRST + timedelta(days=13))
        if forecasts is None or refs is None:
            self.skipTest("requires the first downloaded forecast and reference batch")
        init = midnight(FIRST)
        for forecast_item, ref_item in zip(city_responses(forecasts), city_responses(refs), strict=True):
            city, forecast, grid = forecast_item
            ref_city, ref, ref_grid = ref_item
            self.assertEqual(city, ref_city)
            hours = forecast_hourly(forecast, FIRST)
            ref_hours = hourly_values(ref, init, 336, {"precipitation": "mm"})
            ref_lookup = {key: (value, ref_grid) for key, value
                          in zip(ref_hours["time"], ref_hours["precipitation"], strict=True)}
            for lead, start_index, end_index in ((1, 1, 25), (7, 145, 169)):
                row = make_record(city, init, lead, hours, ref_lookup, grid, ref_grid)
                self.assertEqual(row["forecast_valid_utc"], init + timedelta(days=lead))
                self.assertEqual(row["forecast_rainfall_mm"],
                                 math.fsum(hours["precipitation"][start_index:end_index]))
                self.assertEqual(row["era5_rainfall_mm"],
                                 math.fsum(ref_hours["precipitation"][start_index:end_index]))
            missing_hour = hours["time"][1]
            del ref_lookup[missing_hour]
            with self.assertRaisesRegex(ValueError, "missing_reference_hours"):
                make_record(city, init, 1, hours, ref_lookup, grid, ref_grid)

    def test_wrong_units_and_timestamp_are_rejected(self):
        forecasts = load_cache("forecast", FIRST, FIRST)
        if forecasts is None:
            self.skipTest("requires the first downloaded forecast batch")
        forecast = forecasts[0]
        forecast["hourly_units"]["precipitation"] = "m"
        with self.assertRaisesRegex(ValueError, "unit_mismatch"):
            forecast_hourly(forecast, FIRST)
        forecast["hourly_units"]["precipitation"] = "mm"
        forecast["hourly"]["time"][1] = forecast["hourly"]["time"][0]
        with self.assertRaisesRegex(ValueError, "invalid_hourly_axis"):
            forecast_hourly(forecast, FIRST)


    def test_invalid_historical_payload_is_not_cached_or_used_in_dataset(self):
        last = FIRST + timedelta(days=13)
        forecast = load_cache("forecast", FIRST, FIRST)
        reference = load_cache("reference", FIRST, last)
        if forecast is None or reference is None:
            self.skipTest("requires genuine cached pilot responses")
        forecast[0]["hourly"]["pressure_msl"][24] = 100000
        reference[0]["hourly"]["precipitation"][24] = -0.1

        for job, payload in ((("forecast", FIRST, FIRST), forecast),
                             (("reference", FIRST, last), reference)):
            with self.subTest(kind=job[0]), TemporaryDirectory() as temp, patch(
                "acquire_historical.DATA", Path(temp)
            ), patch("acquire_historical.time.sleep"), patch("acquire_historical.urlopen") as network:
                response = network.return_value.__enter__.return_value
                response.status = 200
                response.read.return_value = json.dumps(payload).encode()
                result = Acquisition(FIRST).fetch(job)
                self.assertEqual(result, "failed")
                self.assertFalse(list((Path(temp) / "cache").rglob("*.json")))

        with patch("preprocess_historical.jobs", return_value=[("reference", FIRST, last)]), patch(
            "preprocess_historical.load_cache", return_value=reference
        ):
            index, missing = reference_index(FIRST)
        self.assertTrue(all(not hours for hours in index.values()))
        self.assertIn("out_of_range: precipitation", missing[0]["reason"])

        with patch("preprocess_historical.reference_index", return_value=(index, missing)), patch(
            "preprocess_historical.dates", return_value=[FIRST]
        ), patch("preprocess_historical.load_cache", return_value=forecast):
            frame, _, _, _, rejected = build(FIRST)
        self.assertTrue(frame.empty)
        self.assertTrue(any(row["rows"] == 7 and "out_of_range: pressure_msl" in row["reason"]
                            for row in rejected))


if __name__ == "__main__":
    unittest.main()
