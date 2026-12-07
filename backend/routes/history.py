from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.db_models import Prediction, Location


history_router = APIRouter()


# =========================================================
# GET ALL HISTORY
# =========================================================

@history_router.get("/api/history")
def get_history(limit: int = 100):

    db: Session = SessionLocal()

    try:
        predictions = (
            db.query(Prediction)
            .order_by(Prediction.created_at.desc())
            .limit(limit)
            .all()
        )

        return {
            "count": len(predictions),
            "results": [
                {
                    "id": p.id,
                    "location_id": p.location_id,
                    "latitude": p.latitude,
                    "longitude": p.longitude,
                    "lead_time_days": p.lead_time_days,
                    "forecast_rain": p.forecast_rain,
                    "ensemble_spread": p.ensemble_spread,
                    "pressure_zscore": p.pressure_zscore,
                    "wind_speed_10m": p.wind_speed_10m,
                    "spatial_pressure_anomaly": p.spatial_pressure_anomaly,
                    "rain_3day_accum": p.rain_3day_accum,
                    "error_growth_index": p.error_growth_index,
                    "bust_probability": p.bust_probability,
                    "estimated_error_mm": p.estimated_error_mm,
                    "is_bust": p.is_bust,
                    "risk_level": p.risk_level,
                    "created_at": p.created_at.isoformat()
                }
                for p in predictions
            ]
        }

    finally:
        db.close()


# =========================================================
# GET HISTORY FOR LOCATION
# =========================================================

@history_router.get("/api/history/{location_id}")
def get_location_history(location_id: int, limit: int = 100):

    db: Session = SessionLocal()

    try:
        location = (
            db.query(Location)
            .filter(Location.id == location_id)
            .first()
        )

        if location is None:
            raise HTTPException(
                status_code=404,
                detail="Location not found"
            )

        predictions = (
            db.query(Prediction)
            .filter(Prediction.location_id == location_id)
            .order_by(Prediction.created_at.desc())
            .limit(limit)
            .all()
        )

        return {
            "location": {
                "id": location.id,
                "name": location.name,
                "state": location.state,
                "latitude": location.latitude,
                "longitude": location.longitude
            },
            "count": len(predictions),
            "results": [
                {
                    "id": p.id,
                    "lead_time_days": p.lead_time_days,
                    "bust_probability": p.bust_probability,
                    "estimated_error_mm": p.estimated_error_mm,
                    "is_bust": p.is_bust,
                    "risk_level": p.risk_level,
                    "created_at": p.created_at.isoformat()
                }
                for p in predictions
            ]
        }

    finally:
        db.close()