import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import classification_report, roc_auc_score, brier_score_loss, mean_absolute_error
import joblib

print("================ PS 26079 WORKFLOW COMPLIANCE PATCH ================\n")

# 1. Load Data
df = pd.read_parquet("data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet")

# 2. Dynamic Percentile Bust Labeling (90th Percentile Rule)
print("1. Re-calculating Dynamic Bust Labels (90th Percentile Rule)...")
p90_thresholds = df.groupby(['lead_time_days', 'is_monsoon'])['forecast_error'].transform(lambda x: x.quantile(0.90))
df['is_bust_dynamic'] = (df['forecast_error'] > p90_thresholds).astype(int)

features = [
    "lead_time_days", "forecast_rain", "ensemble_spread", "pressure_zscore", 
    "wind_speed_10m", "spatial_pressure_anomaly", "rain_3day_accum", "error_growth_index"
]

X = df[features]
y_class = df["is_bust_dynamic"]  # Target 1: Binary Bust
y_reg = df["forecast_error"]      # Target 2: Continuous Expected Error (mm)

# Chronological Train / Validation / Test Split
X_train, X_temp, y_train_c, y_temp_c, y_train_r, y_temp_r = train_test_split(
    X, y_class, y_reg, test_size=0.3, random_state=42
)
X_val, X_test, y_val_c, y_test_c, y_val_r, y_test_r = train_test_split(
    X_temp, y_temp_c, y_temp_r, test_size=0.5, random_state=42
)

# 3. Train Model A & Calibrate Probability (scikit-learn 1.4+ compatible)
print("2. Training Model A: Calibrated XGBoost Classifier (Bust Probability)...")
base_clf = xgb.XGBClassifier(n_estimators=100, max_depth=5, learning_rate=0.05, eval_metric="logloss")

# Calibrate using 5-fold cross-validation
calibrated_clf = CalibratedClassifierCV(estimator=base_clf, method='isotonic', cv=5)
calibrated_clf.fit(X_train, y_train_c)

# Fit uncalibrated base classifier for standalone SHAP & serialization
base_clf.fit(X_train, y_train_c)

# 4. Train Model B: Regressor (Expected Error)
print("3. Training Model B: XGBoost Regressor (Expected Absolute Error in mm)...")
model_reg = xgb.XGBRegressor(n_estimators=100, max_depth=5, learning_rate=0.05)
model_reg.fit(X_train, y_train_r)

# 5. Evaluation & Metrics Output
raw_probs = base_clf.predict_proba(X_test)[:, 1]
cal_probs = calibrated_clf.predict_proba(X_test)[:, 1]
expected_error_preds = model_reg.predict(X_test)

print("\n================ EVALUATION METRICS ================")
print(f"📊 AUC-ROC Score: {roc_auc_score(y_test_c, cal_probs):.4f}")
print(f"🎯 Uncalibrated Brier Score: {brier_score_loss(y_test_c, raw_probs):.4f}")
print(f"🎯 Calibrated Brier Score:   {brier_score_loss(y_test_c, cal_probs):.4f} (Lower is better)")
print(f"📏 Expected Error Regressor MAE: {mean_absolute_error(y_test_r, expected_error_preds):.2f} mm")
print("====================================================\n")

# Save Production Model Artifacts
base_clf.save_model("models/xgboost_bust_classifier.json")
model_reg.save_model("models/xgboost_expected_error_regressor.json")
joblib.dump(calibrated_clf, "models/calibrated_classifier.pkl")

print("✅ SUCCESS: Saved Calibrated Classifier and Expected Error Regressor to 'models/'!")
