import os
import glob
import pandas as pd
import numpy as np
import xgboost as xgb
import joblib

print("================ PS26079 COMPREHENSIVE PIPELINE AUDIT ================\n")

# Path definitions
data_dir = "data_processed"
models_dir = "models"
matrix_path = os.path.join(data_dir, "india_forecast_error_matrix_2017_2019_augmented.parquet")

# 1. Inspect Parquet
if os.path.exists(matrix_path):
    df = pd.read_parquet(matrix_path)
    print(f"Total Rows: {len(df):,}")
    print(f"Total Columns: {len(df.columns)}")
    print("Columns List:\n", list(df.columns))
    
    # Check target distribution if columns exist
    if "is_bust" in df.columns:
        bust_counts = df["is_bust"].value_counts(normalize=True) * 100
        print(f"\nBust Distribution (%):\n{bust_counts.to_string()}")
    elif "bust_label" in df.columns:
        bust_counts = df["bust_label"].value_counts(normalize=True) * 100
        print(f"\nBust Distribution (%):\n{bust_counts.to_string()}")
    else:
        print("\n⚠️ No explicit 'is_bust' or 'bust_label' column found in Parquet!")

    # Check for direct leakage columns
    leakage_cols = [c for c in ["observed_rain", "observed_rainfall", "actual_rain", "forecast_error", "absolute_error"] if c in df.columns]
    print(f"\nPotential Ground Truth Columns in Dataset: {leakage_cols}")
else:
    print(f"❌ Primary Parquet file not found at {matrix_path}")

print("\n================ Saved Artifacts Audit ================")
clf_pkl = os.path.join(models_dir, "calibrated_classifier.pkl")
clf_json = os.path.join(models_dir, "xgboost_bust_classifier.json")
reg_json = os.path.join(models_dir, "xgboost_expected_error_regressor.json")

if os.path.exists(clf_json):
    clf = xgb.XGBClassifier()
    clf.load_model(clf_json)
    features = clf.get_booster().feature_names
    print(f"Classifier JSON Feature Count: {len(features)}")
    print(f"Classifier Features: {features}")

if os.path.exists(reg_json):
    reg = xgb.XGBRegressor()
    reg.load_model(reg_json)
    reg_features = reg.get_booster().feature_names
    print(f"\nRegressor JSON Feature Count: {len(reg_features)}")
    print(f"Regressor Features: {reg_features}")

print("\n==============================================================")
