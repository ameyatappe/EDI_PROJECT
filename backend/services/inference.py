import os
import pandas as pd
import numpy as np
import xgboost as xgb
import joblib

# The strict 8 features the model was trained on
FEATURE_COLS = [
    "lead_time_days",
    "forecast_rain",
    "ensemble_spread",
    "pressure_zscore",
    "wind_speed_10m",
    "spatial_pressure_anomaly",
    "rain_3day_accum",
    "error_growth_index"
]

class InferenceEngine:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(InferenceEngine, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
        
    def __init__(self):
        if self._initialized:
            return
            
        self.base_clf = None
        self.calibrated_clf = None
        self.model_reg = None
        self._initialized = True
        
    def load_models(self, model_dir: str):
        """Loads models from the specified directory."""
        try:
            clf_path = os.path.join(model_dir, "xgboost_bust_classifier.json")
            if os.path.exists(clf_path):
                self.base_clf = xgb.XGBClassifier()
                self.base_clf.load_model(clf_path)
                
            calib_path = os.path.join(model_dir, "calibrated_classifier.pkl")
            if os.path.exists(calib_path):
                self.calibrated_clf = joblib.load(calib_path)
                
            reg_path = os.path.join(model_dir, "xgboost_bust_regressor.json")
            if not os.path.exists(reg_path):
                # Fallback to the other regressor name if present
                reg_path = os.path.join(model_dir, "xgboost_expected_error_regressor.json")
                
            if os.path.exists(reg_path):
                self.model_reg = xgb.XGBRegressor()
                self.model_reg.load_model(reg_path)
        except Exception as e:
            print(f"Error loading models: {e}")

    @property
    def is_ready(self) -> bool:
        return (self.base_clf is not None or self.calibrated_clf is not None)

    def _get_risk_level(self, prob: float) -> str:
        if prob > 0.75:
            return "CRITICAL"
        elif prob > 0.5:
            return "HIGH"
        return "NORMAL"

    def predict(self, inputs: list[dict]) -> list[dict]:
        """
        Predict batch of inputs.
        Expects dictionaries containing the 8 features + latitude & longitude.
        """
        if not self.is_ready:
            raise RuntimeError("Classifier model not loaded.")
            
        # Extract features ensuring strict ordering
        features_list = []
        metadata_list = []
        for inp in inputs:
            metadata_list.append({
                "latitude": inp.get("latitude", 0.0),
                "longitude": inp.get("longitude", 0.0)
            })
            features_list.append({k: inp.get(k, 0.0) for k in FEATURE_COLS})
            
        df_input = pd.DataFrame(features_list)
        
        # Predict Probabilities
        if self.calibrated_clf is not None:
            probs = self.calibrated_clf.predict_proba(df_input)[:, 1]
        else:
            probs = self.base_clf.predict_proba(df_input)[:, 1]
            
        # Predict Magnitudes
        errors = np.zeros(len(df_input))
        if self.model_reg is not None:
            errors = self.model_reg.predict(df_input)
            errors = np.maximum(0.0, errors)
            
        results = []
        for i in range(len(df_input)):
            prob = float(probs[i])
            results.append({
                "latitude": metadata_list[i]["latitude"],
                "longitude": metadata_list[i]["longitude"],
                "bust_probability": round(prob, 4),
                "estimated_error_mm": round(float(errors[i]), 2),
                "is_bust": prob > 0.5,
                "risk_level": self._get_risk_level(prob)
            })
            
        return results

# Expose a singleton instance
engine = InferenceEngine()
