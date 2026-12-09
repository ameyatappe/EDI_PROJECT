from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
import json
from threading import Event, Lock
from time import monotonic
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
import pytest

from backend.main import create_app
from backend.services.genuine import (
    CACHE_TTL, OUTAGE_COOLDOWN_SECONDS, REPLAY_DATE, ForecastArchive, timestamp,
)


@pytest.fixture
def genuine_cycles():
    source = ForecastArchive()
    days = (REPLAY_DATE - timedelta(days=1), REPLAY_DATE)
    return {day: source.replay_path(day).read_bytes() for day in days}


def test_single_flight_is_per_cycle(tmp_path, genuine_cycles):
    now = timestamp(REPLAY_DATE) + timedelta(hours=12)
    archive = ForecastArchive(tmp_path, offline=False, clock=lambda: now)
    entered = {day: Event() for day in genuine_cycles}
    calls = Counter()
    lock = Lock()
    release = Event()

    def provider(url, *, timeout):
        init = parse_qs(urlsplit(url).query)["run"][0][:10]
        day = next(day for day in genuine_cycles if str(day) == init)
        with lock:
            calls[day] += 1
        entered[day].set()
        assert release.wait(4)
        return BytesIO(genuine_cycles[day])

    with patch("backend.services.genuine.urlopen", side_effect=provider), ThreadPoolExecutor(12) as pool:
        work = [(day, pool.submit(archive.get, "current", day))
                for _ in range(6) for day in genuine_cycles]
        try:
            assert all(event.wait(3) for event in entered.values())
        finally:
            release.set()
        assert all(flight.result(timeout=4)[0] == day for day, flight in work)
        assert all(archive.get("current", day)[2]["delivery"] == "cache" for day in genuine_cycles)
    assert calls == dict.fromkeys(genuine_cycles, 1)


def test_stale_is_served_during_refresh_then_replaced(tmp_path, genuine_cycles):
    now = timestamp(REPLAY_DATE) + timedelta(hours=12)
    archive = ForecastArchive(tmp_path, offline=False, clock=lambda: now)
    payload = genuine_cycles[REPLAY_DATE]
    fetched = now - CACHE_TTL
    archive._write_cache(REPLAY_DATE, json.loads(payload), fetched)
    release, entered = Event(), Event()

    def provider(*args, **kwargs):
        entered.set()
        assert release.wait(4)
        return BytesIO(payload)

    with patch("backend.services.genuine.urlopen", side_effect=provider) as upstream:
        assert archive.get("current")[2]["delivery"] == "cache"
        upstream.assert_not_called()
        now += timedelta(seconds=1)
        with ThreadPoolExecutor(8) as pool:
            try:
                rows = [pool.submit(archive.get, "current") for _ in range(8)]
                assert entered.wait(2)
                for row in rows:
                    assert row.result(timeout=1)[2]["freshness"] == "stale"
                flight = archive._cycles[REPLAY_DATE].flight
                assert flight is not None and not flight.done()
                assert json.loads(archive.current_path(REPLAY_DATE).read_bytes())["fetched_at"] == fetched.isoformat()
            finally:
                release.set()
        assert flight.result(timeout=4)[1] == now
        assert archive.get("current")[2]["freshness"] == "recent"
        assert json.loads(archive.current_path(REPLAY_DATE).read_bytes())["fetched_at"] == now.isoformat()
        upstream.assert_called_once()


def test_stalled_provider_deadline_cooldown_and_recovery(tmp_path, genuine_cycles):
    now = timestamp(REPLAY_DATE) + timedelta(hours=12)
    offset = 0
    archive = ForecastArchive(tmp_path, offline=False, clock=lambda: now, ticker=lambda: monotonic() + offset)
    release = Event()

    def stalled(url, *, timeout):
        assert 0 < timeout <= 0.2
        assert release.wait(4)
        return BytesIO(genuine_cycles[REPLAY_DATE])

    with TestClient(create_app(archive=archive, load_regressor=False)) as client:
        try:
            with patch("backend.services.genuine.REQUEST_BUDGET_SECONDS", 0.2), patch(
                "backend.services.genuine.urlopen", side_effect=stalled
            ) as upstream:
                started = monotonic()
                result = client.get("/api/forecast/Pune?mode=current")
                assert result.status_code == 503
                assert result.json()["detail"]["code"] == "forecast_unavailable"
                assert monotonic() - started < 1
                flight = archive._cycles[REPLAY_DATE].flight
                assert flight is not None and not flight.done()
                upstream.assert_called_once()
                release.set()
                assert flight.result(timeout=3) is None
                assert not archive.current_path(REPLAY_DATE).exists()
                for _ in range(4):
                    assert client.get("/api/forecast/Pune?mode=current").status_code == 503
                upstream.assert_called_once()
        finally:
            release.set()
        offset += OUTAGE_COOLDOWN_SECONDS + 1
        with patch("backend.services.genuine.urlopen",
                   return_value=BytesIO(genuine_cycles[REPLAY_DATE])) as upstream:
            assert client.get("/api/forecast/Pune?mode=current").status_code == 200
            upstream.assert_called_once()


def test_older_cycle_keeps_retrieval_age_separate_from_elapsed_window(tmp_path, genuine_cycles):
    now = timestamp(REPLAY_DATE) + timedelta(hours=12)
    archive = ForecastArchive(tmp_path, offline=False, clock=lambda: now)
    older = REPLAY_DATE - timedelta(days=1)
    archive._write_cache(older, json.loads(genuine_cycles[older]), now - timedelta(seconds=45))
    with TestClient(create_app(archive=archive, load_regressor=False)) as client, patch(
        "backend.services.genuine.urlopen", side_effect=HTTPError("https://example.test", 429, "", {}, None)
    ):
        result = client.get("/api/forecast/Pune?mode=current")
        assert result.status_code == 200
        first, second, third, *_ = result.json()["results"]
        assert first["data_origin"]["freshness"] == "older_cycle"
        assert first["data_origin"]["retrieval_freshness"] == "recent"
        assert first["data_origin"]["retrieval_age_seconds"] == 45
        assert first["initialization_age_seconds"] == 36 * 3600
        assert [r["forecast_window_status"] for r in (first, second, third)] == [
            "elapsed", "in_progress", "upcoming",
        ]

def test_batch_shares_one_provider_deadline(tmp_path, genuine_cycles):
    now = timestamp(REPLAY_DATE) + timedelta(hours=12)
    archive = ForecastArchive(tmp_path, offline=False, clock=lambda: now)
    with TestClient(create_app(archive=archive, load_regressor=False)) as client, patch(
        "backend.services.genuine.urlopen",
        side_effect=[BytesIO(body) for body in genuine_cycles.values()],
    ) as upstream, patch.object(archive, "_download", wraps=archive._download) as download:
        points = [{"city": "Pune", "lead_day": 1, "init": str(day), "mode": "current"}
                  for day in genuine_cycles]
        response = client.post("/api/predict-batch", json={"points": points})
        assert response.status_code == 200
        first, second = download.call_args_list
        assert first.args[1] == second.args[1]
        assert upstream.call_count == 2
