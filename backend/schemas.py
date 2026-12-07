from pydantic import BaseModel, Field
from typing import List

class PointInferenceRequest(BaseModel):
    """
    Schema for a single point inference request.
    Enforces domain validation bounds for India and requires 8 specific features.
    """
    # Domain validation bounds for India
    latitude: float = Field(..., ge=6.0, le=37.5, description="Latitude within India bounds (6.0°N to 37.5°N)")
    longitude: float = Field(..., ge=68.0, le=97.5, description="Longitude within India bounds (68.0°E to 97.5°E)")
    
    # 8 Required Features for the ML Models
    lead_time_days: float = Field(default=3.0, ge=1.0, le=10.0, description="Forecast lead time in days")
    forecast_rain: float = Field(default=45.0, ge=0.0, description="Forecasted rainfall amount")
    ensemble_spread: float = Field(default=2.5, ge=0.0, description="Ensemble spread of the forecast")
    pressure_zscore: float = Field(default=0.1, description="Pressure Z-score")
    wind_speed_10m: float = Field(default=5.2, ge=0.0, description="Wind speed at 10 meters height")
    spatial_pressure_anomaly: float = Field(default=-1.2, description="Spatial pressure anomaly")
    rain_3day_accum: float = Field(default=15.0, ge=0.0, description="3-day rainfall accumulation")
    error_growth_index: float = Field(default=0.45, ge=0.0, description="Calculated error growth index")

class BatchGridRequest(BaseModel):
    """
    Schema for batch processing multiple points.
    """
    points: List[PointInferenceRequest]

class PredictionResponse(BaseModel):
    """
    Response schema for model predictions.
    """
    bust_probability: float = Field(..., description="Probability of a forecast bust")
    bust_predicted: bool = Field(..., description="Boolean indicating if a bust is predicted")
    expected_error_mm: float = Field(..., description="Expected error in mm from the regressor")
    risk_level: str = Field(..., description="Risk level (e.g., Low, Moderate, High)")

class SystemHealthResponse(BaseModel):
    """
    Response schema for system health checks.
    """
    status: str
    model_state: str
    cache_status: str

class HistoricalMetricsResponse(BaseModel):
    """
    Response schema for serving historical performance metrics.
    """
    auc_roc: float
    mae: float
    threshold: str
    records: str
