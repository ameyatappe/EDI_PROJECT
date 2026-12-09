"""Validate Open-Meteo hourly weather before using or storing it."""
from datetime import UTC, datetime, time, timedelta
import json
import math
from sys import float_info

CITIES = {
    "Pune": (18.5204, 73.8567), "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090), "Chennai": (13.0827, 80.2707),
    "Guwahati": (26.1445, 91.7362),
}
UNITS = {
    "precipitation": "mm", "temperature_2m": "°C", "relative_humidity_2m": "%",
    "pressure_msl": "hPa", "wind_speed_10m": "m/s", "cloud_cover": "%",
}
FORECAST_HOUR_COUNT = 192
REFERENCE_UNITS = {"precipitation": "mm"}

# Broad QC bounds for these gridded hourly products, not forecast bust thresholds.
# The wind, rainfall and sea-level pressure bounds allow margin beyond the WMO
# recorded non-tornadic gust, 60-minute rainfall and sea-level pressure extremes.
# https://wmo.int/sites/default/files/2024-07/Table_Records_02Jul2024.pdf
RANGES = {
    "relative_humidity_2m": (0, 100),  # percent
    "cloud_cover": (0, 100),          # percent
    "precipitation": (0, 500),        # millimetres per hour
    "wind_speed_10m": (0, 150),       # metres per second
    "pressure_msl": (800, 1100),      # hectopascals, reduced to sea level
}


def reject_constant(token):
    raise ValueError(f"nonfinite_json_constant: {token}")


def decode_json(body):
    try:
        return json.loads(body, parse_constant=reject_constant)
    except (ValueError, RecursionError) as error:
        raise ValueError("invalid_provider_json") from error


def finite_number(value):
    return type(value) in (int, float) and -float_info.max <= value <= float_info.max


def midnight(day):
    return datetime.combine(day, time.min, tzinfo=UTC)


def hour_key(stamp):
    return stamp.replace(tzinfo=None).isoformat(timespec="minutes")


def grid_distance(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    hav = (math.sin((lat2 - lat1) / 2) ** 2 +
           math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(hav))


def city_responses(payload):
    if not isinstance(payload, list) or len(payload) != len(CITIES):
        raise ValueError("location_count")
    for i, ((city, coords), response) in enumerate(zip(CITIES.items(), payload, strict=True)):
        if not isinstance(response, dict):
            raise ValueError("invalid_location_response")
        location = response.get("location_id", i)
        if type(location) is not int or location != i:
            raise ValueError("location_order")
        lat, lon = response.get("latitude"), response.get("longitude")
        if not (finite_number(lat) and finite_number(lon)
                and -90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("invalid_grid")
        grid = (lat, lon)
        if grid_distance(coords, grid) > 50:
            raise ValueError("grid_too_far_from_requested_city")
        yield city, response, grid


def validate_values(values, *, field):
    lower, upper = RANGES.get(field, (-float_info.max, float_info.max))
    for value in values:
        if not finite_number(value):
            raise ValueError(f"missing_or_nonfinite_values: {field}")
        if not lower <= value <= upper:
            raise ValueError(f"out_of_range: {field}")


def hourly_values(response, start, count, required, *, initial_precipitation_nullable=False):
    if not isinstance(response, dict):
        raise ValueError("invalid_location_response")
    offset = response.get("utc_offset_seconds")
    if type(offset) is not int or offset != 0:
        raise ValueError("non_utc_data")
    hourly = response.get("hourly")
    units = response.get("hourly_units")
    if not isinstance(hourly, dict) or not isinstance(units, dict):
        raise ValueError("invalid_hourly_structure")
    expected = [hour_key(start + timedelta(hours=i)) for i in range(count)]
    if hourly.get("time") != expected:
        raise ValueError("invalid_hourly_axis")
    for field, unit in required.items():
        if units.get(field) != unit:
            raise ValueError(f"unit_mismatch: {field}")
        values = hourly.get(field)
        if not isinstance(values, list) or len(values) != count:
            raise ValueError(f"invalid_series_length: {field}")
        # Hour zero has no preceding forecast interval. All other hours must be complete.
        if initial_precipitation_nullable and field == "precipitation" and values[0] is None:
            values = values[1:]
        validate_values(values, field=field)
    return hourly


def forecast_hourly(response, day):
    return hourly_values(response, midnight(day), FORECAST_HOUR_COUNT, UNITS,
                         initial_precipitation_nullable=True)


def forecast_batch(payload, day):
    return {city: (forecast_hourly(response, day), grid)
            for city, response, grid in city_responses(payload)}


def reference_batch(payload, first, last):
    count = 24 * ((last - first).days + 1)
    return {
        city: (hourly_values(response, midnight(first), count, REFERENCE_UNITS), grid)
        for city, response, grid in city_responses(payload)
    }
