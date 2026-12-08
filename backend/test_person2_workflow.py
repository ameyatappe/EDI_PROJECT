import requests
import time
import sys

BASE_URL = "http://127.0.0.1:8000"

def print_header(title):
    print(f"\n{'='*50}\n[TEST] {title}\n{'='*50}")

def print_result(step, status, elapsed_ms, details=""):
    color = "\033[92m" if status == "PASS" else "\033[91m"
    reset = "\033[0m"
    print(f"{step:.<40} {color}{status}{reset} ({elapsed_ms:.2f} ms) {details}")
    if status == "FAIL":
        print("Tests aborted due to failure.")
        sys.exit(1)

def test_health_check():
    print_header("System Health Check")
    start = time.time()
    try:
        response = requests.get(f"{BASE_URL}/api/health")
        elapsed = (time.time() - start) * 1000
        
        assert response.status_code == 200, f"Expected status 200, got {response.status_code}"
        data = response.json()
        
        assert data.get("status") == "online", f"Expected status 'online', got {data.get('status')}"
        required_keys = ['status', 'model_state', 'cache_status']
        for key in required_keys:
            assert key in data, f"Missing key in response: {key}"
            
        print_result("Health Check Endpoint", "PASS", elapsed)
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        print_result("Health Check Endpoint", "FAIL", elapsed, str(e))

def test_geojson_grid():
    print_header("GeoJSON Grid Validation")
    start = time.time()
    try:
        response = requests.get(f"{BASE_URL}/api/bust-map")
        elapsed = (time.time() - start) * 1000
        
        assert response.status_code == 200, f"Expected status 200, got {response.status_code}"
        data = response.json()
        
        assert data.get("type") == "FeatureCollection", "Missing or invalid 'type'"
        features = data.get("features", [])
        assert isinstance(features, list), "'features' must be a list"
        
        if features:
            first_feature = features[0]
            assert "geometry" in first_feature, "Feature missing 'geometry'"
            assert "coordinates" in first_feature["geometry"], "Geometry missing 'coordinates'"
            coords = first_feature["geometry"]["coordinates"]
            assert len(coords) == 2, "Coordinates must be [longitude, latitude]"
            
            # Simple bounds check for India
            lon, lat = coords
            assert 68.0 <= lon <= 98.0, f"Longitude out of bounds: {lon}"
            assert 6.0 <= lat <= 38.0, f"Latitude out of bounds: {lat}"
            
        print_result("GeoJSON validation", "PASS", elapsed)
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        print_result("GeoJSON validation", "FAIL", elapsed, str(e))

def test_historical_metrics():
    print_header("Historical Metrics Service")
    start = time.time()
    try:
        response = requests.get(f"{BASE_URL}/api/historical-stats")
        elapsed = (time.time() - start) * 1000
        
        assert response.status_code == 200, f"Expected status 200, got {response.status_code}"
        data = response.json()
        
        overall = data["test"]["overall"]
        auc_roc = overall["classification"]["roc_auc"]
        assert data["version"] == "genuine-ifs-era5-v1"
        assert overall["coverage"]["rows"] == 3220
        assert 0 <= auc_roc <= 1
        assert "reanalysis" in data["verification_reference"]
        print_result("Historical Metrics Endpoint", "PASS", elapsed, f"Test ROC AUC={auc_roc:.4f}")
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        print_result("Historical Metrics Endpoint", "FAIL", elapsed, str(e))

def test_schema_guardrail():
    print_header("Schema Guardrail Test (Negative Validation)")
    
    # Test 1: Latitude out of bounds
    start = time.time()
    try:
        payload_bad_lat = {
            "latitude": 95.0, # Violates ge=6.0, le=37.5
            "longitude": 75.0,
            "forecast_rainfall": 10.0
        }
        # Fixed: Using /api/predict instead of /predict
        response = requests.post(f"{BASE_URL}/api/predict", json=payload_bad_lat)
        elapsed = (time.time() - start) * 1000
        
        assert response.status_code == 422, f"Expected status 422 for bad latitude, got {response.status_code}"
        print_result("Negative Test - Bad Latitude", "PASS", elapsed)
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        print_result("Negative Test - Bad Latitude", "FAIL", elapsed, str(e))

    # Test 2: Negative rainfall
    start = time.time()
    try:
        payload_bad_rain = {
            "latitude": 20.0,
            "longitude": 75.0,
            "forecast_rainfall": -10.0
        }
        # Fixed: Using /api/predict instead of /predict
        response = requests.post(f"{BASE_URL}/api/predict", json=payload_bad_rain)
        elapsed = (time.time() - start) * 1000
        
        assert response.status_code == 422, f"Expected status 422 for bad rainfall, got {response.status_code}"
        print_result("Negative Test - Bad Rainfall", "PASS", elapsed)
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        print_result("Negative Test - Bad Rainfall", "FAIL", elapsed, str(e))

if __name__ == "__main__":
    print(f"Starting Backend Workflow Tests for Person 2 at {BASE_URL}")
    test_health_check()
    test_geojson_grid()
    test_historical_metrics()
    test_schema_guardrail()
    print("\nAll tests completed successfully.")
