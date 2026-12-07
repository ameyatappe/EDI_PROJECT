import os
import pandas as pd
import xgboost as xgb

print("================ ANTIGRAVITY RUN VERIFICATION ================\n")

# 1. Check generated Parquet files
parquet_files = [
    "data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet",
    "data_processed/india_forecast_error_matrix_2021_2023.parquet",
    "data_processed/regime_features_2017_2023.parquet"
]

for file in parquet_files:
    if os.path.exists(file):
        df = pd.read_parquet(file)
        print(f"✅ FOUND: {file}")
        print(f"   └── Rows: {len(df):,} | Columns: {len(df.columns)} | Nulls: {df.isnull().sum().sum()}")
    else:
        print(f"❌ MISSING: {file}")

print("\n--------------------------------------------------------------")

# 2. Check trained Model JSON
model_path = "models/xgboost_bust_detector.json"
if os.path.exists(model_path):
    try:
        model = xgb.XGBClassifier()
        model.load_model(model_path)
        print(f"✅ FOUND: {model_path}")
        print(f"   └── Model successfully loaded into memory!")
    except Exception as e:
        print(f"⚠️ MODEL ERROR: Unable to load model ({e})")
else:
    print(f"❌ MISSING: {model_path}")

print("\n==============================================================")
