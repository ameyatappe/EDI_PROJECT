"""Fetch the predeclared independent sample into an isolated research cache."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Event, Lock
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from scripts.acquire_historical import atomic_write, dates, request_details
from scripts.provider_validation import decode_json, forecast_batch, reference_batch

START = date(2026, 10, 1)
END = date(2026, 11, 25)
CACHE = Path(__file__).resolve().parents[1] / "data_processed" / "research_9e"


def jobs():
    verify_through = END + timedelta(days=7)
    for offset in range(0, (verify_through - START).days + 1, 14):
        first = START + timedelta(days=offset)
        yield "reference", first, min(first + timedelta(days=13), verify_through)
    for day in dates(START, END):
        yield "forecast", day, day


def cache_path(kind, first, last):
    return CACHE / kind / f"{first}_{last}.json"


def acquire():
    stop = Event()
    lock = Lock()
    next_slot = monotonic()
    deadline = next_slot + 180

    def fetch(job):
        nonlocal next_slot
        kind, first, last = job
        target = cache_path(*job)
        if target.exists():
            return "cached"
        with lock:
            slot = max(monotonic(), next_slot)
            next_slot = slot + 0.75
        if stop.is_set() or slot >= deadline:
            return "not_attempted"
        sleep(max(0, slot - monotonic()))
        if stop.is_set():
            return "not_attempted"
        endpoint, params = request_details(kind, first, last)
        try:
            with urlopen(endpoint + "?" + urlencode(params), timeout=10) as response:
                body = response.read(500_001)
            if len(body) > 500_000:
                raise ValueError("size")
            payload = decode_json(body)
            if kind == "forecast":
                forecast_batch(payload, first)
            else:
                reference_batch(payload, first, last)
            target.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(target, body)
            return "saved"
        except HTTPError as error:
            if error.code in (403, 429):
                stop.set()
            error.close()
            return f"http_{error.code}"
        except (OSError, ValueError) as error:
            return type(error).__name__

    with ThreadPoolExecutor(3) as pool:
        work = list(jobs())
        for job, status in zip(work, pool.map(fetch, work), strict=True):
            print(*(str(x) for x in job), status, flush=True)


if __name__ == "__main__":
    acquire()
