import os
import joblib
import xgboost as xgb
import pandas as pd
import numpy as np

print("================ PRODUCTION INFERENCE VERIFICATION ================\n")

models_dir = "models"
clf_json = os.path.join(models_dir, "xgboost_bust_classifier.json")
clf_pkl = os.path.join(models_dir, "calibrated_classifier.pkl")
reg_json = os.path.join(models_dir, "xgboost_expected_error_regressor.json")

# Load Regressor
reg = xgb.XGBRegressor()
reg.load_model(reg_json)
print(f"✅ Loaded Regressor: {os.path.basename(reg_json)}")

# Load Calibrated Classifier if available, otherwise XGBClassifier JSON
if os.path.exists(clf_pkl):
    clf = joblib.load(clf_pkl)
    print(f"✅ Loaded Calibrated Classifier: {os.path.basename(clf_pkl)}")
    feature_names = reg.get_booster().feature_names
else:
    clf = xgb.XGBClassifier()
    clf.load_model(clf_json)
    print(f"✅ Loaded Classifier: {os.path.basename(clf_json)}")
    feature_names = clf.get_booster().feature_names

# Build sample input vector aligned with trained features
sample_data = {col: [0.0] for col in feature_names}
sample_df = pd.DataFrame(sample_data)

# Inject domain test values
if "forecast_rain" in sample_df.columns: sample_df["forecast_rain"] = 52.4
if "lead_time_days" in sample_df.columns: sample_df["lead_time_days"] = 3
if "tmax" in sample_df.columns: sample_df["tmax"] = 34.5
if "tmin" in sample_df.columns: sample_df["tmin"] = 24.1
if "diurnal_temp_range" in sample_df.columns: sample_df["diurnal_temp_range"] = 10.4
if "temp_mean" in sample_df.columns: sample_df["temp_mean"] = 29.3

# Predict
bust_prob = clf.predict_proba(sample_df)[0][1]
expected_error = reg.predict(sample_df)[0]

print("\n---------------- INFERENCE RESULTS ----------------")
print(f"🎯 Forecast Bust Probability : {bust_prob * 100:.2f}%")
print(f"📏 Expected Rainfall Error   : {expected_error:.2f} mm")
print("==============================================================")
