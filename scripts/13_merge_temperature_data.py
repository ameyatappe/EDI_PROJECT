import pandas as pd
import numpy as np
import os

print("================ MERGING TMAX & TMIN DATASETS ================\n")

# 1. Load CSVs from data_raw
tmax_path = os.path.join("data_raw", "tmax_2017_2023.csv")
tmin_path = os.path.join("data_raw", "tmin_2017_2023.csv")

tmax_df = pd.read_csv(tmax_path)
tmin_df = pd.read_csv(tmin_path)

print("1. Merging temperature records on (time, lat, lon)...")
temp_df = pd.merge(tmax_df, tmin_df, on=["time", "lat", "lon"], how="inner")

print("2. Cleaning ocean fill values (>60.0°C)...")
temp_df["tmax"] = temp_df["tmax"].mask(temp_df["tmax"] > 60.0, np.nan)
temp_df["tmin"] = temp_df["tmin"].mask(temp_df["tmin"] > 60.0, np.nan)

print("3. Calculating diurnal temperature range and daily mean...")
temp_df["diurnal_temp_range"] = temp_df["tmax"] - temp_df["tmin"]
temp_df["temp_mean"] = (temp_df["tmax"] + temp_df["tmin"]) / 2.0
temp_df = temp_df.dropna(subset=["diurnal_temp_range"])

# Standardize coordinates to match primary Parquet file
temp_df = temp_df.rename(columns={
    "time": "timestamp",
    "lat": "latitude",
    "lon": "longitude"
})

print(f"   └── Clean land temperature records: {len(temp_df):,}")

# 2. Merge with Parquet Matrix
parquet_path = os.path.join("data_processed", "india_forecast_error_matrix_2017_2019_augmented.parquet")

if os.path.exists(parquet_path):
    print("\n4. Joining with primary feature Parquet matrix...")
    df_main = pd.read_parquet(parquet_path)
    
    df_main["timestamp"] = pd.to_datetime(df_main["timestamp"])
    temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
    
    temp_features = temp_df[["timestamp", "latitude", "longitude", "tmax", "tmin", "diurnal_temp_range", "temp_mean"]].drop_duplicates()
    
    df_merged = pd.merge(
        df_main,
        temp_features,
        on=["timestamp", "latitude", "longitude"],
        how="left"
    )
    
    df_merged["diurnal_temp_range"] = df_merged["diurnal_temp_range"].fillna(df_merged["diurnal_temp_range"].median())
    df_merged["temp_mean"] = df_merged["temp_mean"].fillna(df_merged["temp_mean"].median())
    
    df_merged.to_parquet(parquet_path)
    print(f"✅ SUCCESS: Updated '{parquet_path}' ({len(df_merged):,} rows | {len(df_merged.columns)} cols)!")
else:
    output_temp_path = os.path.join("data_processed", "temperature_features_2017_2023.parquet")
    temp_df.to_parquet(output_temp_path)
    print(f"✅ SUCCESS: Saved standalone temperature features to '{output_temp_path}'!")

print("\n==============================================================")
