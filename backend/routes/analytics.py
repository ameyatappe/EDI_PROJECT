from fastapi import APIRouter
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.db_models import Prediction


analytics_router = APIRouter()


# =========================================================
# ANALYTICS SUMMARY
# =========================================================

@analytics_router.get("/api/analytics/summary")
def analytics_summary():

    db: Session = SessionLocal()

    try:
        total = db.query(Prediction).count()

        busts = (
            db.query(Prediction)
            .filter(Prediction.is_bust == True)
            .count()
        )

        non_busts = total - busts

        avg_probability = (
            db.query(
                func.avg(Prediction.bust_probability)
            ).scalar()
        )

        avg_error = (
            db.query(
                func.avg(Prediction.estimated_error_mm)
            ).scalar()
        )

        max_error = (
            db.query(
                func.max(Prediction.estimated_error_mm)
            ).scalar()
        )

        return {
            "total_predictions": total,
            "total_busts": busts,
            "total_non_busts": non_busts,
            "bust_rate": round(
                (busts / total) * 100,
                2
            ) if total else 0,
            "average_bust_probability": round(
                float(avg_probability),
                4
            ) if avg_probability is not None else 0,
            "average_expected_error_mm": round(
                float(avg_error),
                2
            ) if avg_error is not None else 0,
            "maximum_expected_error_mm": round(
                float(max_error),
                2
            ) if max_error is not None else 0
        }

    finally:
        db.close()


# =========================================================
# FULL ANALYTICS
# =========================================================

@analytics_router.get("/api/analytics")
def analytics():

    db: Session = SessionLocal()

    try:
        predictions = (
            db.query(Prediction)
            .order_by(Prediction.created_at.asc())
            .all()
        )

        return {
            "count": len(predictions),
            "results": [
                {
                    "id": p.id,
                    "latitude": p.latitude,
                    "longitude": p.longitude,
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