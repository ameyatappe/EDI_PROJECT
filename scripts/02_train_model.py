import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
import xgboost as xgb

print("Loading cleaned 2017-2019 dataset...")
df = pd.read_parquet("data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet")

features = ["lead_time_days", "forecast_rain", "ensemble_spread", "pressure_zscore", "wind_speed_10m", "spatial_pressure_anomaly", "rain_3day_accum", "error_growth_index"]
X = df[features]
y = df["is_bust"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

print("Training XGBoost Forecast-Bust Classifier...")
model = xgb.XGBClassifier(n_estimators=100, max_depth=5, learning_rate=0.05, eval_metric="logloss")
model.fit(X_train, y_train)

preds = model.predict_proba(X_test)[:, 1]
print(f"\n📊 AUC-ROC Score: {roc_auc_score(y_test, preds):.4f}")
print("\nClassification Report:\n")
print(classification_report(y_test, (preds > 0.5).astype(int)))

model.save_model("models/xgboost_bust_detector.json")
print("✅ SUCCESS: Trained model saved to 'models/xgboost_bust_detector.json'!")
