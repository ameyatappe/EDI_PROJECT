import time
import requests
import json
import random

# Base URL for the FastAPI backend
BASE_URL = "http://127.0.0.1:8000"

def generate_mock_grid(num_points=100):
    grid = []
    for _ in range(num_points):
        point = {
            "latitude": round(random.uniform(8.0, 37.0), 2),
            "longitude": round(random.uniform(68.0, 97.0), 2),
            "lead_time_days": float(random.randint(1, 10)),
            "forecast_rain": round(random.uniform(0.0, 100.0), 2),
            "ensemble_spread": round(random.uniform(0.0, 15.0), 2),
            "pressure_zscore": round(random.uniform(-3.0, 3.0), 2),
            "wind_speed_10m": round(random.uniform(0.0, 25.0), 2),
            "spatial_pressure_anomaly": round(random.uniform(-10.0, 10.0), 2),
            "rain_3day_accum": round(random.uniform(0.0, 200.0), 2),
            "error_growth_index": round(random.uniform(0.0, 1.0), 2)
        }
        grid.append(point)
    return grid

def test_health():
    print(f"Checking health at {BASE_URL}/api/health...")
    try:
        response = requests.get(f"{BASE_URL}/api/health")
        response.raise_for_status()
        print("Health check passed:", response.json())
        return True
    except requests.exceptions.RequestException as e:
        print("Health check failed:", e)
        if hasattr(e.response, 'text'):
            print("Response:", e.response.text)
        return False

def test_batch_inference():
    num_points = 150
    print(f"\nGenerating {num_points} mock grid points...")
    grid_data = {"points": generate_mock_grid(num_points)}
    
    print(f"Sending batch inference request to {BASE_URL}/api/predict-batch...")
    start_time = time.time()
    try:
        response = requests.post(f"{BASE_URL}/api/predict-batch", json=grid_data)
        response.raise_for_status()
        end_time = time.time()
        
        data = response.json()
        print("\n--- Batch Inference Results ---")
        print(f"Total points processed: {data.get('count')}")
        print(f"Server-side inference time: {data.get('inference_time_seconds')} seconds")
        print(f"Total round-trip time: {end_time - start_time:.4f} seconds")
        print("\nSample of predictions (first 3):")
        print(json.dumps(data.get('results')[:3], indent=2))
        
    except requests.exceptions.RequestException as e:
        print("Batch inference failed:", e)
        if hasattr(e.response, 'text'):
            print("Response:", e.response.text)

if __name__ == "__main__":
    if test_health():
        test_batch_inference()
