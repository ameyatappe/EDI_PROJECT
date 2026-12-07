import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import roc_auc_score, brier_score_loss, mean_absolute_error
import joblib

print("================ RETRAINING XGBOOST DUAL MODELS ================\n")

df = pd.read_parquet("data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet")

# Dynamic 90th Percentile Bust Threshold
p90 = df.groupby(['lead_time_days', 'is_monsoon'])['forecast_error'].transform(lambda x: x.quantile(0.90))
df['is_bust_dynamic'] = (df['forecast_error'] > p90).astype(int)

# Base and Temperature Feature Set
base_features = [
    "lead_time_days", "forecast_rain", "ensemble_spread", "pressure_zscore", 
    "wind_speed_10m", "spatial_pressure_anomaly", "rain_3day_accum", "error_growth_index"
]

features = [f for f in base_features if f in df.columns]
for extra_col in ["diurnal_temp_range", "temp_mean", "tmax", "tmin"]:
    if extra_col in df.columns:
        features.append(extra_col)

print(f"Training features ({len(features)}): {features}\n")

X = df[features]
y_class = df["is_bust_dynamic"]
y_reg = df["forecast_error"]

X_train, X_test, y_train_c, y_test_c, y_train_r, y_test_r = train_test_split(
    X, y_class, y_reg, test_size=0.2, random_state=42
)

# Model A: Calibrated Classifier
print("1. Training Calibrated Classifier...")
base_clf = xgb.XGBClassifier(n_estimators=100, max_depth=5, learning_rate=0.05, eval_metric="logloss", random_state=42)
calibrated_clf = CalibratedClassifierCV(estimator=base_clf, method='isotonic', cv=5)
calibrated_clf.fit(X_train, y_train_c)
base_clf.fit(X_train, y_train_c)

# Model B: Error Regressor
print("2. Training Expected Error Regressor...")
model_reg = xgb.XGBRegressor(n_estimators=100, max_depth=5, learning_rate=0.05, random_state=42)
model_reg.fit(X_train, y_train_r)

# Validation Metrics
cal_probs = calibrated_clf.predict_proba(X_test)[:, 1]
reg_preds = model_reg.predict(X_test)

print("\n=================== MODEL PERFORMANCE ===================")
print(f"📊 Calibrated AUC-ROC:      {roc_auc_score(y_test_c, cal_probs):.4f}")
print(f"🎯 Calibrated Brier Score:  {brier_score_loss(y_test_c, cal_probs):.4f}")
print(f"📏 Regressor MAE:           {mean_absolute_error(y_test_r, reg_preds):.2f} mm")

# Overwrite artifacts in models/ directory
base_clf.save_model("models/xgboost_bust_classifier.json")
model_reg.save_model("models/xgboost_expected_error_regressor.json")
joblib.dump(calibrated_clf, "models/calibrated_classifier.pkl")

print("\n✅ SUCCESS: Production models saved to 'models/'!")
print("==============================================================")
