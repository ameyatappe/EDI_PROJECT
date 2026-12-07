import pandas as pd
import xgboost as xgb
import shap
import matplotlib.pyplot as plt

print("Generating SHAP TreeExplainer Plot...")

# 1. Load sample dataset and model
df = pd.read_parquet("data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet")
features = [
    "lead_time_days", "forecast_rain", "ensemble_spread", "pressure_zscore", 
    "wind_speed_10m", "spatial_pressure_anomaly", "rain_3day_accum", "error_growth_index"
]
X = df[features].sample(1000, random_state=42)

model = xgb.XGBClassifier()
model.load_model("models/xgboost_bust_classifier.json")

# 2. Compute SHAP Values
explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(X)

# 3. Save Summary Plot
plt.figure(figsize=(10, 6))
shap.summary_plot(shap_values, X, show=False)
plt.title("PS 26079 Engine - Feature Importance Drivers (SHAP)", fontsize=14)
plt.tight_layout()
plt.savefig("models/shap_summary_plot.png", dpi=300)
print("✅ SUCCESS: Saved SHAP summary plot to 'models/shap_summary_plot.png'!")
