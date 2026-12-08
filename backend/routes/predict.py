import time
from typing import List

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat
from sqlalchemy.orm import Session

from backend.services.inference import engine
from backend.database import SessionLocal
from backend.db_models import Location, Prediction


predict_router = APIRouter()


# =========================================================
# REQUEST MODELS
# =========================================================

class PointRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    latitude: FiniteFloat = Field(ge=6, le=38.5)
    longitude: FiniteFloat = Field(ge=66.5, le=100)
    lead_time_days: FiniteFloat = Field(ge=1, le=10)
    forecast_rain: FiniteFloat = Field(ge=0)
    ensemble_spread: FiniteFloat = Field(ge=0)
    pressure_zscore: FiniteFloat
    wind_speed_10m: FiniteFloat = Field(ge=0)
    spatial_pressure_anomaly: FiniteFloat
    rain_3day_accum: FiniteFloat = Field(ge=0)
    error_growth_index: FiniteFloat


class BatchRequest(BaseModel):
    points: List[PointRequest] = Field(min_length=1, max_length=500)


# =========================================================
# DATABASE HELPER
# =========================================================

def save_prediction(input_data: dict, result: dict):
    """
    Save a single ML prediction to SQLite.
    """

    db: Session = SessionLocal()

    try:
        latitude = float(input_data["latitude"])
        longitude = float(input_data["longitude"])

        # -------------------------------------------------
        # Find existing location
        # -------------------------------------------------
        location = (
            db.query(Location)
            .filter(
                Location.latitude == latitude,
                Location.longitude == longitude
            )
            .first()
        )

        # -------------------------------------------------
        # Create location if it doesn't exist
        # -------------------------------------------------
        if location is None:
            location = Location(
                name=f"Location ({latitude:.4f}, {longitude:.4f})",
                state=None,
                latitude=latitude,
                longitude=longitude
            )

            db.add(location)
            db.commit()
            db.refresh(location)

        # -------------------------------------------------
        # Create prediction record
        # -------------------------------------------------
        prediction = Prediction(
            location_id=location.id,

            latitude=latitude,
            longitude=longitude,

            lead_time_days=float(input_data["lead_time_days"]),
            forecast_rain=float(input_data["forecast_rain"]),
            ensemble_spread=float(input_data["ensemble_spread"]),
            pressure_zscore=float(input_data["pressure_zscore"]),
            wind_speed_10m=float(input_data["wind_speed_10m"]),
            spatial_pressure_anomaly=float(
                input_data["spatial_pressure_anomaly"]
            ),
            rain_3day_accum=float(input_data["rain_3day_accum"]),
            error_growth_index=float(
                input_data["error_growth_index"]
            ),

            bust_probability=float(result["bust_probability"]),
            estimated_error_mm=float(result["estimated_error_mm"]),

            is_bust=bool(result["is_bust"]),
            risk_level=str(result["risk_level"])
        )

        db.add(prediction)
        db.commit()
        db.refresh(prediction)

        return prediction.id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# =========================================================
# SINGLE PREDICTION
# =========================================================

@predict_router.post("/api/predict")
def predict_single(data: PointRequest):

    if not engine.is_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model engine not loaded"
        )

    try:
        input_dict = (
            data.model_dump()
            if hasattr(data, "model_dump")
            else data.dict()
        )

        # Run ML inference
        results = engine.predict([input_dict])
        result = results[0]

        # Save result to database
        prediction_id = save_prediction(
            input_dict,
            result
        )

        # Add database ID to response
        result["prediction_id"] = prediction_id

        return result

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference error: {str(e)}"
        )


# =========================================================
# BATCH PREDICTION
# =========================================================

@predict_router.post("/api/predict-batch")
def predict_batch(data: BatchRequest):

    if not engine.is_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model engine not loaded"
        )

    start_time = time.time()

    try:
        input_dicts = [
            pt.model_dump()
            if hasattr(pt, "model_dump")
            else pt.dict()
            for pt in data.points
        ]

        # Run ML inference
        results = engine.predict(input_dicts)

        # Save every prediction
        prediction_ids = []

        for input_dict, result in zip(input_dicts, results):
            prediction_id = save_prediction(
                input_dict,
                result
            )

            result["prediction_id"] = prediction_id
            prediction_ids.append(prediction_id)

        return {
            "count": len(results),
            "inference_time_seconds": round(
                time.time() - start_time,
                4
            ),
            "results": results
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference error: {str(e)}"
        )


# =========================================================
# HEALTH CHECK
# =========================================================

@predict_router.get("/api/health")
def health_check():
    if not engine.is_ready:
        raise HTTPException(503, detail="Legacy synthetic model is unavailable")
    return {
        "status": "ONLINE",
        "models_loaded": True,
        "data_scope": "legacy_synthetic_demo",
    }
