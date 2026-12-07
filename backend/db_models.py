from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)

from backend.database import Base


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String, nullable=False)
    state = Column(String, nullable=True)

    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)

    location_id = Column(
        Integer,
        ForeignKey("locations.id"),
        nullable=True
    )

    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    lead_time_days = Column(Float, nullable=False)

    forecast_rain = Column(Float, nullable=False)
    ensemble_spread = Column(Float, nullable=False)
    pressure_zscore = Column(Float, nullable=False)
    wind_speed_10m = Column(Float, nullable=False)
    spatial_pressure_anomaly = Column(Float, nullable=False)
    rain_3day_accum = Column(Float, nullable=False)
    error_growth_index = Column(Float, nullable=False)

    bust_probability = Column(Float, nullable=False)
    estimated_error_mm = Column(Float, nullable=False)

    is_bust = Column(Boolean, nullable=False)
    risk_level = Column(String, nullable=False)

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )