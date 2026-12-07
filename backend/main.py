import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import engine as db_engine, Base
import backend.db_models

from backend.routes.predict import predict_router
from backend.routes.map_routes import map_router
from backend.routes.history import history_router
from backend.routes.analytics import analytics_router
from backend.services.inference import engine
from backend.services.geojson_service import geojson_service


app = FastAPI(
    title="Weather Forecast Bust Detection API",
    description="AI-Based Weather Forecast Bust Detection API",
    version="1.0.0"
)


# ---------------------------------------------------------
# CORS
# ---------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# API ROUTES
# ---------------------------------------------------------

app.include_router(predict_router)
app.include_router(map_router)
app.include_router(history_router)
app.include_router(analytics_router)


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_DIR = os.path.join(
    BASE_DIR,
    "models"
)

CACHE_FILE = os.path.join(
    BASE_DIR,
    "grid_cache.json"
)


# ---------------------------------------------------------
# STARTUP
# ---------------------------------------------------------

@app.on_event("startup")
def startup_event():

    print("Initializing Weather Forecast Bust Detection API...")

    # -----------------------------------------------------
    # DATABASE
    # -----------------------------------------------------

    print("Initializing database...")

    try:
        Base.metadata.create_all(bind=db_engine)
        print("Database initialized successfully.")

    except Exception as e:
        print(f"Database initialization failed: {e}")


    # -----------------------------------------------------
    # ML MODELS
    # -----------------------------------------------------

    print(f"Loading models from: {MODEL_DIR}")

    try:

        engine.load_models(MODEL_DIR)

        print("Models loaded successfully.")

    except Exception as e:

        print(f"Model loading failed: {e}")


    # -----------------------------------------------------
    # GRID CACHE
    # -----------------------------------------------------

    print(f"Loading grid cache from: {CACHE_FILE}")

    try:

        geojson_service.load_grid(CACHE_FILE)

        print("Grid cache loaded successfully.")

    except Exception as e:

        print(f"Grid cache loading failed: {e}")


    # -----------------------------------------------------
    # MODEL WARMUP
    # -----------------------------------------------------

    if engine.is_ready:

        print("Model engine is ready.")
        print("Warming up model engine...")

        dummy_input = {

            "lead_time_days": 1.0,

            "forecast_rain": 0.0,

            "ensemble_spread": 0.0,

            "pressure_zscore": 0.0,

            "wind_speed_10m": 5.0,

            "spatial_pressure_anomaly": 0.0,

            "rain_3day_accum": 0.0,

            "error_growth_index": 0.0,

            "latitude": 20.0,

            "longitude": 80.0
        }

        try:

            engine.predict([dummy_input])

            print("Warmup complete.")

        except Exception as e:

            print(f"Warmup failed: {e}")

    else:

        print("WARNING: ML models are not loaded.")
        print(
            "The API can start, but prediction endpoints "
            "will be unavailable."
        )


# ---------------------------------------------------------
# ROOT ENDPOINT
# ---------------------------------------------------------

@app.get("/")
def root():

    return {
        "message": "Weather Forecast Bust Detection API",
        "status": "running",
        "docs": "/docs"
    }


# ---------------------------------------------------------
# RUN DIRECTLY
# ---------------------------------------------------------

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )