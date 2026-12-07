from sqlalchemy import Column, Integer, Float, String, DateTime, Boolean
from datetime import datetime
from backend.database import Base

class PredictionHistory(Base):
    __tablename__ = "prediction_history"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    bust_probability = Column(Float, nullable=False)
    estimated_error_mm = Column(Float, nullable=False)
    is_bust = Column(Boolean, nullable=False)
    risk_level = Column(String, nullable=False)