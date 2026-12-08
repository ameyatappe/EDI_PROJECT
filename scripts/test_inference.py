"""HTTP smoke checks for the genuine forecast API (offline replay supported)."""
import requests

BASE_URL = "http://127.0.0.1:8000"


def test_health():
    response = requests.get(f"{BASE_URL}/api/health", timeout=10)
    response.raise_for_status()
    assert response.json()["model_version"] == "genuine-ifs-era5-v1"


def test_batch_inference():
    points = [
        {"city": city, "lead_day": lead, "mode": "replay"}
        for city in ("Pune", "Mumbai", "Delhi", "Chennai", "Guwahati")
        for lead in range(1, 8)
    ]
    response = requests.post(f"{BASE_URL}/api/predict-batch", json={"points": points}, timeout=10)
    response.raise_for_status()
    data = response.json()
    assert data["count"] == len(data["results"]) == 35
    for row, point in zip(data["results"], points, strict=True):
        assert (row["city"], row["lead_day"]) == (point["city"], point["lead_day"])
        assert row["data_origin"]["mode"] == "historical_replay"
        assert 0 <= row["bust_probability"] <= 1
        assert row["is_bust"] == (row["bust_probability"] >= 0.20)


if __name__ == "__main__":
    test_health()
    test_batch_inference()
