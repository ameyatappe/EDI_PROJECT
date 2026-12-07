import pandas as pd
import xgboost as xgb
from sklearn.metrics import classification_report, roc_auc_score

print("Loading out-of-sample 2021-2023 dataset...")
df = pd.read_parquet("data_processed/india_forecast_error_matrix_2021_2023.parquet")

print("Applying feature engineering...")
daily_stats = df.groupby('timestamp')['pressure_zscore'].transform('mean')
df['spatial_pressure_anomaly'] = df['pressure_zscore'] - daily_stats
df = df.sort_values(by=['latitude', 'longitude', 'timestamp', 'lead_time_days'])
df['rain_3day_accum'] = df.groupby(['latitude', 'longitude'])['observed_rain'].transform(lambda x: x.rolling(3, min_periods=1).sum())
df['error_growth_index'] = round(df['ensemble_spread'] * df['lead_time_days'], 3)

features = ["lead_time_days", "forecast_rain", "ensemble_spread", "pressure_zscore", "wind_speed_10m", "spatial_pressure_anomaly", "rain_3day_accum", "error_growth_index"]
X_test = df[features]
y_test = df["is_bust"]

print("Loading trained XGBoost model...")
model = xgb.XGBClassifier()
model.load_model("models/xgboost_bust_detector.json")

print("Evaluating Out-of-Sample Performance...")
preds = model.predict_proba(X_test)[:, 1]
print(f"\nAUC-ROC Score: {roc_auc_score(y_test, preds):.4f}")
print("\nClassification Report:\n")
print(classification_report(y_test, (preds > 0.5).astype(int)))
