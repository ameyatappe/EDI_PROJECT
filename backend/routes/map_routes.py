from fastapi import APIRouter, Query, HTTPException, status
from backend.services.geojson_service import geojson_service
from backend.services.inference import engine

map_router = APIRouter()

@map_router.get("/api/health")
def health_check():
    if engine.is_ready:
        return {"status": "ONLINE", "models_loaded": True}
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Models not loaded")

@map_router.get("/api/bust-map/bbox")
def get_bust_map_bbox(
    min_lat: float = Query(...),
    max_lat: float = Query(...),
    min_lon: float = Query(...),
    max_lon: float = Query(...)
):
    try:
        geojson = geojson_service.get_bbox_points_as_geojson(min_lat, max_lat, min_lon, max_lon)
        return geojson
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error filtering bbox: {str(e)}")
