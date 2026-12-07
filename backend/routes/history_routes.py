from fastapi import APIRouter, Query, HTTPException
from backend.services.supabase_service import get_prediction_history, supabase_client

# Import engine as requested by instructions
try:
    from backend.services.inference import engine
except ImportError:
    # Fallback to inference_engine if engine is not explicitly named 'engine'
    from backend.services.inference import inference_engine as engine

router = APIRouter(tags=["Prediction History and Analytics"])

@router.get("/api/history")
async def get_history(limit: int = Query(50, ge=1, le=500)):
    """
    Query the prediction_history table in Supabase.
    Return the latest predictions ordered by created_at descending.
    """
    try:
        data = await get_prediction_history(limit=limit)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/history/{location}")
async def get_history_by_location(location: str, limit: int = Query(50, ge=1, le=500)):
    """
    Accept a location/region name or risk filter parameter.
    Query Supabase for matching historical prediction entries.
    """
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Supabase client not initialized")
    try:
        # We use ilike for case-insensitive matching on location or risk_level
        response = await supabase_client.table("prediction_history") \
            .select("*") \
            .or_(f"location.ilike.%{location}%,risk_level.ilike.%{location}%") \
            .order("created_at", desc=True) \
            .limit(limit) \
            .execute()
        return response.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/analytics")
async def get_analytics():
    """
    Return model evaluation metrics (AUC-ROC: 0.9907, MAE: 1.01mm, drift status).
    """
    return {
        "auc_roc": 0.9907,
        "mae": "1.01mm",
        "drift_status": "stable"
    }

@router.get("/api/analytics/summary")
async def get_analytics_summary():
    """
    Call engine.get_metrics() to expose live prediction counters, cache hit/miss rates, and active critical risk alerts.
    """
    try:
        if hasattr(engine, "get_metrics"):
            metrics = engine.get_metrics()
            return metrics
        else:
            return {
                "message": "engine.get_metrics() not yet implemented in engine instance",
                "live_predictions": 0,
                "cache_hit_rate": 0.0,
                "cache_miss_rate": 0.0,
                "active_critical_risk_alerts": 0
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
