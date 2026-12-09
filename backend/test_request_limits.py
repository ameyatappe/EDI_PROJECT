from concurrent.futures import ThreadPoolExecutor
from shutil import copyfile
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.services.genuine import APPROVED_ARTIFACTS, MODEL_DIR


def test_rejects_large_declared_and_streamed_bodies():
    origin = "https://example.test"
    app = create_app(body_limit=64, rate_limit=8, cors_origins=[origin], load_regressor=False)
    with TestClient(app) as client:
        for headers, body in [
            ({"Content-Length": "200"}, b"{}"),
            ({}, iter([b" " * 40, b" " * 30])),
        ]:
            result = client.post("/api/predict", headers={**headers, "Origin": origin}, content=body)
            assert result.status_code == 413
            assert result.json()["detail"]["code"] == "request_too_large"
            assert result.headers["Access-Control-Allow-Origin"] == origin
        valid = client.post("/api/predict", json={"city": "Pune", "lead_day": 1})
        assert valid.status_code == 200


def test_concurrent_budget_ignores_spoofed_forwarding_and_resets():
    app = create_app(rate_limit=4, load_regressor=False)
    now = 100
    with TestClient(app) as client, patch("backend.request_limits.monotonic", side_effect=lambda: now):
        def call(i):
            return client.get("/api/forecast/Pune", headers={"X-Forwarded-For": f"192.0.2.{i}"})

        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(call, range(8)))
        assert sum(r.status_code == 200 for r in responses) == 4
        limited = [r for r in responses if r.status_code == 429]
        assert len(limited) == 4
        assert all(r.json()["detail"]["code"] == "rate_limit_exceeded" and
                   r.headers["Retry-After"] == "60" for r in limited)
        assert client.get("/api/health").status_code == 200
        now += 60
        assert call(1).status_code == 200


def test_tampered_model_fails_before_deserialization_then_original_rolls_back(tmp_path):
    for name in APPROVED_ARTIFACTS:
        copyfile(MODEL_DIR / name, tmp_path / name)
    artifact = tmp_path / "classifier.joblib"
    artifact.write_bytes(b"changed")
    with patch("genuine_forecast.joblib.load") as load, TestClient(
        create_app(model_directory=tmp_path, load_regressor=False)
    ) as client:
        assert client.get("/api/health").status_code == 503
        assert client.get("/api/dashboard").json()["detail"]["code"] == "model_unavailable"
        load.assert_not_called()
    copyfile(MODEL_DIR / artifact.name, artifact)
    with TestClient(create_app(model_directory=tmp_path, load_regressor=False)) as client:
        assert client.get("/api/health").status_code == 200


def test_model_json_integrity_is_portable_across_checkout_line_endings(tmp_path):
    for endings in (b"\n", b"\r\n"):
        for name in APPROVED_ARTIFACTS:
            artifact = (MODEL_DIR / name).read_bytes()
            if name.endswith(".json"):
                artifact = artifact.replace(b"\r\n", b"\n").replace(b"\n", endings)
            (tmp_path / name).write_bytes(artifact)
        with TestClient(create_app(model_directory=tmp_path, load_regressor=False)) as client:
            assert client.get("/api/health").status_code == 200

    calibration = tmp_path / "calibration.json"
    calibration.write_bytes(calibration.read_bytes().replace(b'"threshold": 0.2', b'"threshold": 0.3'))
    with patch("genuine_forecast.joblib.load") as load, TestClient(
        create_app(model_directory=tmp_path, load_regressor=False)
    ) as client:
        assert client.get("/api/health").status_code == 503
        load.assert_not_called()


def test_unexpected_server_exception_is_sanitized():
    app = create_app(load_regressor=False)

    @app.get("/internal-audit-test")
    async def fail():
        raise RuntimeError("private test detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        result = client.get("/internal-audit-test")
        assert result.status_code == 500
        assert result.json()["detail"]["code"] == "internal_error"
        assert "private test detail" not in result.text
