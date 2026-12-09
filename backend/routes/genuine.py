"""Genuine forecast API and read-only retrospective analysis."""
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from backend.services.genuine import CITIES, REFERENCE, VERSION, ForecastError, timestamp
from genuine_forecast import forecast_features

router = APIRouter(prefix="/api", tags=["Genuine forecast bust demonstration"])
City = Literal["Pune", "Mumbai", "Delhi", "Chennai", "Guwahati"]
Mode = Literal["current", "replay"]
Lead = Annotated[int, Field(ge=1, le=7)]
Percent = Annotated[FiniteFloat, Field(ge=0, le=100)]
Nonnegative = Annotated[FiniteFloat, Field(ge=0)]


class FeatureInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    lead_day: Lead
    valid_month: Annotated[int, Field(ge=1, le=12)]
    valid_day_of_year: Annotated[int, Field(ge=1, le=366)]
    forecast_rainfall_mm: Nonnegative
    forecast_temperature_mean_c: FiniteFloat
    forecast_temperature_min_c: FiniteFloat
    forecast_temperature_max_c: FiniteFloat
    forecast_humidity_mean_pct: Percent
    forecast_msl_pressure_mean_hpa: Annotated[FiniteFloat, Field(gt=0)]
    forecast_wind_mean_ms: Nonnegative
    forecast_wind_max_ms: Nonnegative
    forecast_cloud_mean_pct: Percent

    @model_validator(mode="after")
    def check_summaries(self):
        if not (self.forecast_temperature_min_c <= self.forecast_temperature_mean_c <=
                self.forecast_temperature_max_c) or self.forecast_wind_mean_ms > self.forecast_wind_max_ms:
            raise ValueError("Feature summary values disagree")
        return self


class PointRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: City
    lead_day: Annotated[int, Field(strict=True, ge=1, le=7)]
    init: date | None = None
    mode: Mode | None = None
    features: FeatureInput | None = None

    @model_validator(mode="after")
    def check_calendar(self):
        if "features" in self.model_fields_set and self.features is None:
            raise ValueError("Explicit features must contain all 12 forecast values")
        if self.features is not None:
            if self.init is None or self.mode is not None:
                raise ValueError("Caller-supplied features require init and omit mode")
            try:
                valid = self.init + timedelta(days=self.lead_day)
            except OverflowError as error:
                raise ValueError("Forecast verification date is outside the supported date range") from error
            if (self.features.lead_day, self.features.valid_month, self.features.valid_day_of_year) != (
                    self.lead_day, valid.month, valid.timetuple().tm_yday):
                raise ValueError("Feature lead and calendar disagree with initialization")
        return self


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    points: Annotated[list[PointRequest], Field(min_length=1, max_length=100)]


class DataOrigin(BaseModel):
    mode: Literal["current", "historical_replay", "caller_supplied", "retrospective"]
    delivery: str
    freshness: str
    fetched_at_utc: datetime | None
    retrieval_age_seconds: int | None = None
    retrieval_freshness: Literal["recent", "stale"] | None = None


class Grid(BaseModel):
    latitude: float
    longitude: float


class DailyWeather(BaseModel):
    temperature_mean_c: float
    temperature_min_c: float
    temperature_max_c: float
    humidity_mean_pct: float
    wind_mean_ms: float
    wind_max_ms: float
    cloud_mean_pct: float


class Prediction(BaseModel):
    city: City
    latitude: float
    longitude: float
    forecast_grid: Grid | None
    forecast_init_utc: datetime
    forecast_valid_utc: datetime
    initialization_age_seconds: int | None
    forecast_window_status: Literal["elapsed", "in_progress", "upcoming"]
    accumulation_start_utc: datetime
    accumulation_end_utc: datetime
    lead_day: Lead
    forecast_rainfall_mm: float
    weather: DailyWeather
    bust_probability: float
    is_bust: bool
    risk_level: Literal["BUST_FLAGGED", "BELOW_THRESHOLD"]
    probability_threshold: float
    model_version: str
    forecast_source: str
    verification_reference: str
    data_origin: DataOrigin


class Predictions(BaseModel):
    count: int
    results: list[Prediction]


class HistoricalPrediction(Prediction):
    era5_grid: Grid
    era5_rainfall_mm: float
    signed_rainfall_error_mm: float
    absolute_rainfall_error_mm: float
    actual_bust: bool
    split: str
    retrospective_prediction: Literal[True]
    quality_flag: str


class History(BaseModel):
    count: int
    offset: int
    results: list[HistoricalPrediction]


class Contribution(BaseModel):
    name: str
    value: float
    contribution: float


class Explanation(BaseModel):
    method: Literal["LinearSHAP"]
    scale: str
    background: str
    base_value: float
    raw_model_output: float
    features: list[Contribution]
    global_importance: dict[str, float]


class ExplainedPrediction(BaseModel):
    prediction: Prediction
    explanation: Explanation


class MapGeometry(BaseModel):
    type: Literal["Point"]
    coordinates: tuple[float, float]


class MapFeature(BaseModel):
    type: Literal["Feature"]
    geometry: MapGeometry
    properties: Prediction


class RiskMap(BaseModel):
    type: Literal["FeatureCollection"]
    forecast_init_utc: datetime
    data_origin: DataOrigin
    lead_day: Lead
    features: list[MapFeature]


def service(request):
    current = getattr(request.app.state, "genuine_service", None)
    if current is None:
        raise HTTPException(503, detail={"code": "model_unavailable",
                                         "message": "The approved model bundle is not ready."})
    return current


def score_points(current, points):
    deadline = current.archive.deadline()
    requested = {}
    items = []
    for point in points:
        if point.features is not None:
            features = point.features.model_dump()
            origin = {"mode": "caller_supplied", "delivery": "request", "freshness": "unverified",
                      "fetched_at_utc": None}
            items.append((point.city, point.init, point.lead_day, features, origin, None))
            continue
        key = (point.mode, point.init)
        if key not in requested:
            requested[key] = current.archive.get(*key, deadline=deadline)
        day, forecast, origin = requested[key]
        hourly, grid = forecast[point.city]
        features = forecast_features(hourly, timestamp(day), point.lead_day)
        items.append((point.city, day, point.lead_day, features, origin, grid))
    prob = current.score([item[3] for item in items])
    return [
        current.result(city, day, lead, feat, score, origin, grid)
        for (city, day, lead, feat, origin, grid), score in zip(items, prob, strict=True)
    ], items


@router.get("/health")
def health(request: Request, response: Response):
    current = getattr(request.app.state, "genuine_service", None)
    model_ready = current is not None
    replay_ready = getattr(request.app.state, "replay_ready", False)
    history_ready = model_ready and current.history is not None
    ready = model_ready and (not current.archive.offline or replay_ready)
    if request.app.state.require_history:
        ready = ready and replay_ready and history_ready
    if not ready:
        response.status_code = 503
    return {
        "status": "online" if ready else "unavailable",
        "models_loaded": model_ready, "model_state": "ready" if model_ready else "unavailable",
        "model_version": VERSION if model_ready else None,
        "cache_status": "available" if replay_ready else "unavailable",
        "historical_dataset_ready": history_ready,
        "forecast_mode": ("offline" if current.archive.offline else "live") if model_ready else None,
    }


@router.get("/model-info")
def model_info(request: Request):
    return service(request).information()


@router.get("/benchmarks")
@router.get("/historical-stats", include_in_schema=False)
@router.get("/analytics/summary", include_in_schema=False)
@router.get("/analytics", include_in_schema=False)
def benchmarks(request: Request):
    return {**service(request).evaluation, "verification_reference": REFERENCE}


@router.post("/predict", response_model=Prediction)
def predict(request: Request, point: PointRequest):
    return score_points(service(request), [point])[0][0]


@router.post("/predict-batch", response_model=Predictions)
def predict_batch(request: Request, batch: BatchRequest):
    rows, _ = score_points(service(request), batch.points)
    return {"count": len(rows), "results": rows}


@router.get("/dashboard", response_model=Predictions)
def dashboard(request: Request, lead_day: Lead = 1, init: date | None = None, mode: Mode | None = None):
    points = [PointRequest(city=city, lead_day=lead_day, init=init, mode=mode) for city in CITIES]
    rows, _ = score_points(service(request), points)
    return {"count": len(rows), "results": rows}


@router.get("/forecast/{city}", response_model=Predictions)
def seven_day_forecast(request: Request, city: City, init: date | None = None, mode: Mode | None = None):
    points = [PointRequest(city=city, lead_day=lead, init=init, mode=mode) for lead in range(1, 8)]
    rows, _ = score_points(service(request), points)
    return {"count": len(rows), "results": rows}


@router.get("/bust-map", response_model=RiskMap)
@router.get("/bust-map/bbox", response_model=RiskMap)
def risk_map(request: Request, lead_day: Lead = 1, init: date | None = None,
             mode: Mode | None = None, min_lat: float = Query(-90, ge=-90, le=90),
             max_lat: float = Query(90, ge=-90, le=90),
             min_lon: float = Query(-180, ge=-180, le=180),
             max_lon: float = Query(180, ge=-180, le=180)):
    if min_lat > max_lat or min_lon > max_lon:
        raise ForecastError(422, "invalid_bbox", "Minimum coordinates must be below maximum coordinates.")
    rows = dashboard(request, lead_day, init, mode)["results"]
    return {"type": "FeatureCollection", "forecast_init_utc": rows[0]["forecast_init_utc"],
            "data_origin": rows[0]["data_origin"], "lead_day": lead_day, "features": [
                {"type": "Feature", "geometry": {"type": "Point",
                                                "coordinates": [row["longitude"], row["latitude"]]},
                 "properties": row}
                for row in rows if min_lat <= row["latitude"] <= max_lat and
                min_lon <= row["longitude"] <= max_lon
            ]}


@router.get("/explain/{city}", response_model=ExplainedPrediction)
def explanation(request: Request, city: City, lead_day: Lead = 1, init: date | None = None,
                mode: Mode | None = None):
    current = service(request)
    rows, items = score_points(current, [PointRequest(city=city, lead_day=lead_day, init=init, mode=mode)])
    return {"prediction": rows[0], "explanation": current.local_explanation(items[0][3])}


@router.get("/history", response_model=History)
def historical(request: Request, city: City | None = None, init: date | None = None,
               lead_day: Lead | None = None, offset: int = Query(0, ge=0),
               limit: int = Query(100, ge=1, le=500)):
    current = service(request)
    if current.history is None:
        raise ForecastError(503, "history_unavailable", "The verified historical dataset is unavailable.")
    frame = current.history
    if city is not None:
        frame = frame[frame.city == city]
    if init is not None:
        frame = frame[frame.forecast_init_utc == timestamp(init)]
    if lead_day is not None:
        frame = frame[frame.lead_day == lead_day]
    count = len(frame)
    frame = frame.sort_values(["forecast_init_utc", "city", "lead_day"], ascending=[False, True, True])
    frame = frame.iloc[offset:offset + limit]
    if frame.empty:
        return {"count": count, "offset": offset, "results": []}
    probabilities = current.score(frame)
    origin = {"mode": "retrospective", "delivery": "verified_dataset",
              "freshness": "historical", "fetched_at_utc": None}
    rows = []
    for row, probability in zip(frame.to_dict("records"), probabilities, strict=True):
        result = current.result(
            row["city"], row["forecast_init_utc"].date(), row["lead_day"], row, probability,
            origin, (row["forecast_latitude"], row["forecast_longitude"]),
        )
        result.update(
            era5_grid={"latitude": row["era5_latitude"], "longitude": row["era5_longitude"]},
            era5_rainfall_mm=row["era5_rainfall_mm"],
            signed_rainfall_error_mm=row["signed_rainfall_error_mm"],
            absolute_rainfall_error_mm=row["absolute_rainfall_error_mm"],
            actual_bust=row["absolute_rainfall_error_mm"] > current.model.metadata["bust_absolute_error_strictly_greater_mm"],
            split=row["split"], retrospective_prediction=True, quality_flag=row["quality_flag"],
        )
        rows.append(result)
    return {"count": count, "offset": offset, "results": rows}
