import pandas as pd
import numpy as np
import os

print("================ INTEGRATING TEAM DATA FILES ================\n")

# Path variables
DATA_DIR = "data_processed"

# 1. Load and Merge MJO Features
if os.path.exists("mjo_2017_2023.csv"):
    print("1. Ingesting MJO Phase Data...")
    df_mjo = pd.read_csv("mjo_2017_2023.csv")
    print(f"   └── MJO Records: {len(df_mjo):,}")

# 2. Load and Merge Cyclone Track Flags
if os.path.exists("ibtracs_north_indian_2017_2023.csv"):
    print("2. Ingesting IBTrACS Cyclone Tracks...")
    df_cyclone = pd.read_csv("ibtracs_north_indian_2017_2023.csv")
    print(f"   └── Cyclone Records: {len(df_cyclone):,}")

# 3. Load Main Training Parquet
parquet_path = f"{DATA_DIR}/india_forecast_error_matrix_2017_2019_augmented.parquet"
if os.path.exists(parquet_path):
    df_main = pd.read_parquet(parquet_path)
    print(f"\n3. Main Parquet Loaded: {len(df_main):,} rows | {len(df_main.columns)} columns")
    print("✅ System ready to map MJO and IBTrACS features into primary matrix!")
else:
    print("❌ Base parquet matrix not found.")

print("\n==============================================================")
