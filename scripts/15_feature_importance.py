import pandas as pd
import numpy as np
import xgboost as xgb
import matplotlib.pyplot as plt
import os

print("================ GENERATING FEATURE IMPORTANCE ================\n")

# Load model
clf = xgb.XGBClassifier()
clf.load_model("models/xgboost_bust_classifier.json")

# Extract feature importances
importance = clf.get_booster().get_score(importance_type='gain')
df_imp = pd.DataFrame({
    'Feature': list(importance.keys()),
    'Gain_Score': list(importance.values())
}).sort_values(by='Gain_Score', ascending=False)

print(df_imp.to_string(index=False))

# Plot and save
plt.figure(figsize=(10, 6))
plt.barh(df_imp['Feature'][::-1], df_imp['Gain_Score'][::-1], color='#1f77b4')
plt.title("XGBoost Bust Classifier - Feature Importance (Gain)")
plt.xlabel("Importance Score (Gain)")
plt.ylabel("Feature")
plt.tight_layout()

os.makedirs("models", exist_ok=True)
plot_path = "models/feature_importance.png"
plt.savefig(plot_path, dpi=300)
print(f"\n✅ SUCCESS: Feature importance plot saved to '{plot_path}'!")
print("==============================================================")
