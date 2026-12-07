"""Acquire the approved Open-Meteo JSON archive with a resumable local cache."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
import json
from pathlib import Path
from threading import Lock
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data_processed" / "genuine_open_meteo"
FIRST = date(2024, 3, 14)
LAST = date(2025, 12, 31)
CITIES = {
    "Pune": (18.5204, 73.8567), "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090), "Chennai": (13.0827, 80.2707),
    "Guwahati": (26.1445, 91.7362),
}
UNITS = {
    "precipitation": "mm", "temperature_2m": "°C", "relative_humidity_2m": "%",
    "pressure_msl": "hPa", "wind_speed_10m": "m/s", "cloud_cover": "%",
}
FORECAST = "https://single-runs-api.open-meteo.com/v1/forecast"
REFERENCE = "https://archive-api.open-meteo.com/v1/archive"
BUDGET = 100_000_000
BODY_LIMIT = 500_000


def dates(start, end):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def jobs(start):
    reference_end = LAST + timedelta(days=7)
    for offset in range(0, (reference_end - start).days + 1, 14):
        first = start + timedelta(days=offset)
        last = min(first + timedelta(days=13), reference_end)
        yield "reference", first, last
    for day in dates(start, LAST):
        yield "forecast", day, day


def request_details(kind, start, end):
    query = {
        "latitude": ",".join(str(v[0]) for v in CITIES.values()),
        "longitude": ",".join(str(v[1]) for v in CITIES.values()),
        "timezone": "GMT", "cell_selection": "land",
        "elevation": ",".join(["nan"] * len(CITIES)), "wind_speed_unit": "ms",
    }
    if kind == "forecast":
        query.update(run=f"{start}T00:00", models="ecmwf_ifs",
                     hourly=",".join(UNITS), forecast_days=8)
        return FORECAST, query
    query.update(start_date=str(start), end_date=str(end), models="era5",
                 hourly="precipitation")
    return REFERENCE, query


def atomic_write(path, content):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(content)
    temp.replace(path)


class Acquisition:
    def __init__(self, start):
        self.start = start
        DATA.mkdir(parents=True, exist_ok=True)
        self.log_path = DATA / "acquisition.jsonl"
        self.lock = Lock()
        self.next_request = 0.0
        self.deadline = time.monotonic() + 30 * 60
        self.downloaded = 0
        if self.log_path.exists():
            with self.log_path.open(encoding="utf-8") as stream:
                self.downloaded = sum(json.loads(line).get("bytes", 0) for line in stream)
        self.reserved = 0

    def record(self, **event):
        event["logged_utc"] = datetime.now(UTC).isoformat()
        with self.lock, self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event) + "\n")

    def fetch(self, job):
        kind, first, last = job
        path = DATA / "cache" / kind / f"{first}_{last}.json"
        if path.exists():
            return "cached"
        path.parent.mkdir(parents=True, exist_ok=True)
        endpoint, query = request_details(*job)
        url = endpoint + "?" + urlencode(query)
        identity = {"kind": kind, "start": str(first), "end": str(last)}
        for attempt in range(1, 5):
            with self.lock:
                now = time.monotonic()
                if now >= self.deadline:
                    return "time_limit"
                if self.downloaded + self.reserved + BODY_LIMIT > BUDGET:
                    return "byte_limit"
                self.reserved += BODY_LIMIT
                slot = max(now, self.next_request)
                self.next_request = slot + 0.75
            time.sleep(max(0, slot - time.monotonic()))
            body = b""
            status, retry, delay = "network_error", True, 2 ** (attempt - 1)
            try:
                with urlopen(url, timeout=18) as response:
                    status = response.status
                    body = response.read(BODY_LIMIT)
                payload = json.loads(body)
                if not isinstance(payload, list) or len(payload) != len(CITIES):
                    raise ValueError("expected five location responses")
                required = UNITS if kind == "forecast" else {"precipitation": "mm"}
                incomplete = []
                for city, result in zip(CITIES, payload, strict=True):
                    hourly = result.get("hourly", {})
                    count = 192 if kind == "forecast" else 24 * ((last - first).days + 1)
                    if len(hourly.get("time", [])) != count or any(
                        len(hourly.get(field, [])) != count or
                        result.get("hourly_units", {}).get(field) != unit or
                        None in (hourly.get(field, [])[1:169] if kind == "forecast"
                                 else hourly.get(field, []))
                        for field, unit in required.items()
                    ):
                        incomplete.append(city)
                atomic_write(path, body)
                self.record(**identity, outcome="cached_response",
                            attempt=attempt, status=status, bytes=len(body),
                            incomplete_cities=incomplete)
                return "saved"
            except HTTPError as error:
                status = error.code
                with error:
                    body = error.read(4096)
                retry = status in {408, 429} or status >= 500
                retry_after = error.headers.get("Retry-After", "")
                if retry_after.isdecimal():
                    delay = max(delay, int(retry_after))
                detail = body.decode(errors="replace")[:300]
            except (URLError, TimeoutError, OSError, ValueError) as error:
                detail = str(error)[:300]
            finally:
                with self.lock:
                    self.downloaded += len(body)
                    self.reserved -= BODY_LIMIT
            self.record(**identity, outcome="failed_attempt", status=status,
                        attempt=attempt, detail=detail, bytes=len(body))
            if not retry:
                return "unavailable"
            if attempt < 4:
                # Honor server cooldown across workers, including Retry-After.
                with self.lock:
                    self.next_request = max(self.next_request, time.monotonic() + delay)
                if self.next_request >= self.deadline:
                    return "time_limit"
                time.sleep(delay)
        return "failed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year-2025-only", action="store_true")
    args = parser.parse_args()
    start = date(2025, 1, 1) if args.year_2025_only else FIRST
    clock = time.monotonic()
    acquisition = Acquisition(start)
    counts = {}
    acquisition.record(outcome="started", start=str(start), end=str(LAST))
    with ThreadPoolExecutor(max_workers=3) as executor:
        for number, outcome in enumerate(executor.map(acquisition.fetch, jobs(start)), 1):
            counts[outcome] = counts.get(outcome, 0) + 1
            if number % 50 == 0:
                print(number, counts, flush=True)
    seconds = round(time.monotonic() - clock, 2)
    acquisition.record(outcome="finished", counts=counts, seconds=seconds,
                       total_downloaded_bytes=acquisition.downloaded)
    print(f"{seconds}s | {acquisition.downloaded} bytes | {counts}", flush=True)


if __name__ == "__main__":
    main()
