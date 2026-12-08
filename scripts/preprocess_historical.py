"""Build and validate the genuine forecast–ERA5 feature matrix from cached JSON."""
import argparse
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
import hashlib
import json
import math
from statistics import mean
from urllib.parse import urlencode

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

if __package__:
    from .acquire_historical import (
        CITIES, DATA, FIRST, LAST, UNITS, atomic_write, dates, jobs, request_details,
    )
else:
    from acquire_historical import (
        CITIES, DATA, FIRST, LAST, UNITS, atomic_write, dates, jobs, request_details,
    )

VALIDATION_START = date(2025, 7, 1)
TEST_START = date(2025, 10, 1)
THRESHOLDS = (10, 20, 25)
TARGET = "absolute_rainfall_error_mm"
FEATURES = [
    "lead_day", "valid_month", "valid_day_of_year", "forecast_rainfall_mm",
    "forecast_temperature_mean_c", "forecast_temperature_min_c",
    "forecast_temperature_max_c", "forecast_humidity_mean_pct",
    "forecast_msl_pressure_mean_hpa", "forecast_wind_mean_ms",
    "forecast_wind_max_ms", "forecast_cloud_mean_pct",
]
TARGET_COLUMNS = [
    "era5_rainfall_mm", "signed_rainfall_error_mm", TARGET,
]
KEY = ["forecast_init_utc", "city", "lead_day"]
WINDOW = ["forecast_init_utc", "forecast_valid_utc", "accumulation_start_utc",
          "accumulation_end_utc"]


def midnight(day):
    return datetime.combine(day, time.min, tzinfo=UTC)


def hour_key(stamp):
    return stamp.replace(tzinfo=None).isoformat(timespec="minutes")


def cache_file(kind, start, end):
    return DATA / "cache" / kind / f"{start}_{end}.json"


def load_cache(kind, start, end):
    path = cache_file(kind, start, end)
    if not path.exists():
        return None
    return json.loads(path.read_bytes())


def grid_distance(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    hav = (math.sin((lat2 - lat1) / 2) ** 2 +
           math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(hav))


def city_responses(payload):
    if not isinstance(payload, list) or len(payload) != len(CITIES):
        raise ValueError("location_count")
    for i, ((city, coords), response) in enumerate(zip(CITIES.items(), payload, strict=True)):
        if response.get("location_id", i) != i:
            raise ValueError("location_order")
        lat, lon = response.get("latitude"), response.get("longitude")
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lat, lon)):
            raise ValueError("invalid_grid")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("invalid_grid")
        grid = (lat, lon)
        if grid_distance(coords, grid) > 50:
            raise ValueError("grid_too_far_from_requested_city")
        yield city, response, grid


def hourly_values(response, start, count, required):
    if response.get("utc_offset_seconds") != 0:
        raise ValueError("non_utc_data")
    expected = [hour_key(start + timedelta(hours=i)) for i in range(count)]
    actual = response["hourly"].get("time")
    if actual != expected:
        raise ValueError("invalid_hourly_axis")
    for field, unit in required.items():
        if response["hourly_units"].get(field) != unit:
            raise ValueError("unit_mismatch")
        if len(response["hourly"].get(field, [])) != count:
            raise ValueError("invalid_series_length")
    return response["hourly"]


def validate_values(values, precipitation=False):
    if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise ValueError("missing_or_nonfinite_values")
    if precipitation and any(v < 0 for v in values):
        raise ValueError("negative_precipitation")


def partition(init):
    day = init.date()
    if day >= TEST_START:
        return "test"
    boundary = VALIDATION_START if day < VALIDATION_START else TEST_START
    if init + timedelta(days=7) > midnight(boundary):
        return "purged"
    return "train" if boundary == VALIDATION_START else "validation"


def make_record(city, init, lead, forecast, reference, forecast_grid, reference_grid):
    end = init + timedelta(days=lead)
    beginning = end - timedelta(days=1)
    end_hour = lead * 24
    window = slice(end_hour - 23, end_hour + 1)
    timestamps = forecast["time"][window]
    if len(timestamps) != 24 or timestamps[-1] != hour_key(end):
        raise ValueError("incorrect_accumulation_window")
    try:
        reference_rows = [reference[t] for t in timestamps]
    except KeyError as error:
        raise ValueError("missing_reference_hours") from error
    ref_rain = [row[0] for row in reference_rows]
    ref_grids = {row[1] for row in reference_rows}
    if len(ref_grids) != 1 or reference_grid not in ref_grids:
        raise ValueError("reference_grid_changed_within_window")
    validate_values(ref_rain, precipitation=True)
    fields = {field: forecast[field][window] for field in UNITS}
    for field, series in fields.items():
        validate_values(series, precipitation=(field == "precipitation"))
    observed = math.fsum(ref_rain)
    predicted = math.fsum(fields["precipitation"])
    distance = grid_distance(forecast_grid, reference_grid)
    return dict(
        city=city, requested_latitude=CITIES[city][0], requested_longitude=CITIES[city][1],
        forecast_latitude=forecast_grid[0], forecast_longitude=forecast_grid[1],
        era5_latitude=reference_grid[0], era5_longitude=reference_grid[1],
        grid_separation_km=distance, forecast_init_utc=init, forecast_valid_utc=end,
        accumulation_start_utc=beginning, accumulation_end_utc=end, lead_day=lead,
        forecast_rainfall_mm=predicted, era5_rainfall_mm=observed,
        forecast_temperature_mean_c=mean(fields["temperature_2m"]),
        forecast_temperature_min_c=min(fields["temperature_2m"]),
        forecast_temperature_max_c=max(fields["temperature_2m"]),
        forecast_humidity_mean_pct=mean(fields["relative_humidity_2m"]),
        forecast_msl_pressure_mean_hpa=mean(fields["pressure_msl"]),
        forecast_wind_mean_ms=mean(fields["wind_speed_10m"]),
        forecast_wind_max_ms=max(fields["wind_speed_10m"]),
        forecast_cloud_mean_pct=mean(fields["cloud_cover"]),
        valid_month=end.month, valid_day_of_year=end.timetuple().tm_yday,
        signed_rainfall_error_mm=observed - predicted,
        absolute_rainfall_error_mm=abs(observed - predicted),
        quality_flag="different_source_grid_cells" if distance > 0.001 else "aligned_grid_cells",
        split=partition(init),
    )


def reference_index(start):
    index = {city: {} for city in CITIES}
    missing = []
    for kind, first, last in jobs(start):
        if kind != "reference":
            break
        try:
            payload = load_cache(kind, first, last)
            if payload is None:
                raise ValueError("missing_cache")
            batch = []
            for city, response, grid in city_responses(payload):
                hours = hourly_values(response, midnight(first),
                                      24 * ((last - first).days + 1), {"precipitation": "mm"})
                batch.append((city, hours, grid))
            for city, hours, grid in batch:
                if index[city].keys() & set(hours["time"]):
                    raise RuntimeError("overlapping ERA5 cache chunks")
                index[city].update(zip(hours["time"],
                                      ((rain, grid) for rain in hours["precipitation"]), strict=True))
        except (KeyError, TypeError, ValueError) as error:
            missing.append({"start": str(first), "end": str(last), "reason": str(error)})
    return index, missing


def build(start):
    refs, missing_reference = reference_index(start)
    rows, missing_cycles, rejected = [], [], []
    acquired = 0
    for day in dates(start, LAST):
        try:
            payload = load_cache("forecast", day, day)
            if payload is None:
                missing_cycles.append(str(day))
                continue
            acquired += 1
            responses = list(city_responses(payload))
        except (TypeError, ValueError) as error:
            rejected.append({"cycle": str(day), "reason": str(error), "rows": 35})
            continue
        init = midnight(day)
        for city, response, grid in responses:
            try:
                hourly = hourly_values(response, init, 192, UNITS)
            except (KeyError, TypeError, ValueError) as error:
                rejected.append({"cycle": str(day), "city": city, "reason": str(error), "rows": 7})
                continue
            for lead in range(1, 8):
                ref = refs[city]
                final_hour = hour_key(init + timedelta(days=lead))
                try:
                    rows.append(make_record(city, init, lead, hourly, ref, grid, ref[final_hour][1]))
                except (KeyError, ValueError) as error:
                    reason = "missing_reference_hours" if isinstance(error, KeyError) else str(error)
                    rejected.append({"cycle": str(day), "city": city, "lead": lead,
                                     "reason": reason, "rows": 1})
    return pd.DataFrame(rows), acquired, missing_cycles, missing_reference, rejected


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_matrix(frame):
    require(not frame.empty, "no retained rows")
    require(not frame.duplicated(KEY).any(), "duplicate records")
    require(not frame.isna().any().any(), "missing values")
    require(all(str(frame[c].dt.tz) == "UTC" for c in WINDOW), "UTC timestamps required")
    init = frame.forecast_init_utc
    require((init == init.dt.normalize()).all(), "initializations must be at 00 UTC")
    require(frame.lead_day.between(1, 7).all(), "lead outside day 1–7")
    require((frame.forecast_valid_utc == init + pd.to_timedelta(frame.lead_day, unit="D")).all(),
            "invalid lead endpoint")
    require((frame.forecast_valid_utc == frame.accumulation_end_utc).all() and
            (frame.accumulation_end_utc - frame.accumulation_start_utc == pd.Timedelta(days=1)).all(),
            "invalid accumulation interval")
    require((frame[["forecast_rainfall_mm", "era5_rainfall_mm"]] >= 0).all().all(),
            "negative rainfall")
    require((frame.era5_rainfall_mm - frame.forecast_rainfall_mm ==
             frame.signed_rainfall_error_mm).all() and
            (frame.signed_rainfall_error_mm.abs() == frame[TARGET]).all(), "invalid targets")
    require(not set(FEATURES).intersection(TARGET_COLUMNS) and
            all(name in frame for name in FEATURES), "invalid feature allowlist")
    require(frame.groupby("forecast_init_utc").split.nunique().max() == 1,
            "cycle split across partitions")
    for left, right in (("train", "validation"), ("validation", "test")):
        left_rows, right_rows = frame[frame.split == left], frame[frame.split == right]
        require(not left_rows.empty and not right_rows.empty, "empty partition")
        require(left_rows.accumulation_end_utc.max() <= right_rows.forecast_init_utc.min(),
                "overlapping split verification windows")


def manifest(frame, schema, start, acquired, missing_cycles, missing_reference, rejected, path):
    logs = [json.loads(line) for line in (DATA / "acquisition.jsonl").read_text().splitlines()]
    train = frame.loc[frame.split == "train"]
    prevalence = {}
    for threshold in THRESHOLDS:
        positive_rows = train.loc[train[TARGET] > threshold]
        prevalence[str(threshold)] = {
            "positives": len(positive_rows), "rows": len(train),
            "fraction": len(positive_rows) / len(train),
            "cycles_with_positive_rows": positive_rows.forecast_init_utc.nunique(),
        }
    reports = {}
    for split, rows in frame.groupby("split"):
        reports[split] = {"rows": len(rows), "cycles": rows.forecast_init_utc.nunique(),
                          "first_init": rows.forecast_init_utc.min().isoformat(),
                          "last_init": rows.forecast_init_utc.max().isoformat(),
                          "last_verification_end": rows.accumulation_end_utc.max().isoformat()}
    forecast_url, forecast_query = request_details("forecast", start, start)
    reference_url, reference_query = request_details("reference", start, start)
    return {
        "dataset_version": 1,
        "forecast_source": "Open-Meteo Single Runs API, ECMWF IFS HRES (ecmwf_ifs)",
        "reference_source": "Open-Meteo Historical Weather API, ECMWF ERA5 reanalysis (era5)",
        "attribution": ["https://open-meteo.com/en/docs/single-runs-api",
                        "https://open-meteo.com/en/docs/historical-weather-api",
                        "https://www.ecmwf.int/", "https://climate.copernicus.eu/"],
        "forecast_url_example": forecast_url + "?" + urlencode(forecast_query),
        "reference_url_example": reference_url + "?" + urlencode(reference_query),
        "forecast_units_from_api": UNITS, "reference_rainfall_unit": "mm",
        "requested_cities": CITIES, "first_requested_cycle": str(start),
        "last_requested_cycle": str(LAST), "reference_requested_through": str(LAST + timedelta(days=7)),
        "expected_cycles": (LAST - start).days + 1, "acquired_cycles": acquired,
        "cycles_with_valid_pairs": frame.forecast_init_utc.nunique(), "rows": len(frame),
        "retained_initialization_range_utc": [
            frame.forecast_init_utc.min().isoformat(), frame.forecast_init_utc.max().isoformat(),
        ],
        "retained_verification_range_utc": [
            frame.accumulation_start_utc.min().isoformat(), frame.accumulation_end_utc.max().isoformat(),
        ],
        "rows_by_city": frame.city.value_counts().to_dict(),
        "rows_by_lead_day": {int(key): value for key, value in frame.lead_day.value_counts().items()},
        "missing_cycle_dates": missing_cycles, "missing_reference_chunks": missing_reference,
        "rejected_rows": sum(item["rows"] for item in rejected), "rejections": rejected,
        "acquisition": {
            "successful_responses": sum(e["outcome"] == "cached_response" for e in logs),
            "failed_attempts": sum(e["outcome"] == "failed_attempt" for e in logs),
            "response_bytes": sum(e.get("bytes", 0) for e in logs),
            "elapsed_seconds": sum(e.get("seconds", 0) for e in logs),
            "status_counts": dict(Counter(str(e["status"]) for e in logs if "status" in e)),
        },
        "splits": reports, "validation_start": str(VALIDATION_START), "test_start": str(TEST_START),
        "boundary_policy": "Purge whole cycles with a day-7 endpoint after the next split starts.",
        "training_only_bust_prevalence_strict_gt_mm": prevalence,
        "recommended_bust_threshold_mm": 20,
        "target_definition": "abs(ERA5 precipitation minus forecast precipitation) > 20 mm per 24 hours",
        "feature_columns": FEATURES, "verification_columns_excluded_from_features": TARGET_COLUMNS,
        "schema": {f.name: str(f.type) for f in schema},
        "quality_flag_counts": frame.quality_flag.value_counts().to_dict(),
        "grid_separation_km_by_city": frame.groupby("city").grid_separation_km.agg(["min", "max"]).to_dict("index"),
        "checks": ["unique keys", "no missing retained fields", "UTC and correct leads",
                   "matched exact hourly windows", "API units", "nonnegative precipitation",
                   "grid locations", "whole-cycle partitions", "no cross-boundary verification overlap",
                   "forecast-only feature allowlist", "target arithmetic"],
        "parquet_size_bytes": path.stat().st_size,
        "parquet_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year-2025-only", action="store_true")
    args = parser.parse_args()
    start = date(2025, 1, 1) if args.year_2025_only else FIRST
    frame, acquired, missing_cycles, missing_reference, rejected = build(start)
    validate_matrix(frame)
    expected = 35 * ((LAST - start).days + 1)
    require(len(frame) + 35 * len(missing_cycles) + sum(e["rows"] for e in rejected) == expected,
            "row accounting mismatch")
    table = pa.Table.from_pandas(frame.sort_values(KEY), preserve_index=False)
    output = DATA / "forecast_era5_daily.parquet"
    temp = output.with_suffix(".parquet.tmp")
    pq.write_table(table, temp, compression="zstd")
    temp.replace(output)
    result = manifest(frame, table.schema, start, acquired, missing_cycles, missing_reference, rejected, output)
    atomic_write(DATA / "dataset_manifest.json", (json.dumps(result, indent=2) + "\n").encode())
    print(json.dumps({k: result[k] for k in ("rows", "acquired_cycles", "rejected_rows", "splits",
                                            "training_only_bust_prevalence_strict_gt_mm",
                                            "acquisition")}, indent=2))


if __name__ == "__main__":
    main()
