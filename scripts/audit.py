import pandas as pd
import os

files = [
    "data_processed/india_forecast_error_matrix_2017_2019.parquet",
    "data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet",
    "data_processed/india_forecast_error_matrix_2021_2023.parquet"
]

for f in files:
    if os.path.exists(f):
        df = pd.read_parquet(f)
        nulls = df.isnull().sum().sum()
        print(f"{f}: Exists, Null values: {nulls}")
    else:
        print(f"{f}: DOES NOT EXIST")

print("Checking model file:")
print(f"models/xgboost_bust_detector.json: {os.path.exists('models/xgboost_bust_detector.json')}")
