import os
import glob
import pandas as pd
import xarray as xr

print("================ PROCESSING GRIB FILES VIA ECCODES ================\n")

primary_parquet = os.path.join("data_processed", "india_forecast_error_matrix_2017_2019_augmented.parquet")
df_main = pd.read_parquet(primary_parquet)
print(f"1. Base Parquet matrix loaded: {len(df_main):,} rows | {len(df_main.columns)} columns")

grib_files = glob.glob("data_raw/**/*.grib*", recursive=True)
print(f"2. Found {len(grib_files)} GRIB/GRIB2 files to process.\n")

processed_dfs = []

for grib in grib_files:
    filename = os.path.basename(grib)
    try:
        # Try loading with engine='eccodes'
        ds = xr.open_dataset(grib, engine="eccodes")
        df_grib = ds.to_dataframe().reset_index()
        
        # Standardize coordinates
        rename_map = {}
        for col in df_grib.columns:
            if col.lower() in ["time", "valid_time", "step"]:
                rename_map[col] = "timestamp"
            elif col.lower() in ["latitude", "lat"]:
                rename_map[col] = "latitude"
            elif col.lower() in ["longitude", "lon"]:
                rename_map[col] = "longitude"
                
        df_grib = df_grib.rename(columns=rename_map)
        
        if "timestamp" in df_grib.columns and "latitude" in df_grib.columns:
            processed_dfs.append(df_grib)
            print(f"   └── Parsed successfully: {filename}")
    except Exception as e:
        print(f"   └── Could not open {filename}: {e}")

if processed_dfs:
    grib_data = pd.concat(processed_dfs, ignore_index=True)
    df_main["timestamp"] = pd.to_datetime(df_main["timestamp"])
    grib_data["timestamp"] = pd.to_datetime(grib_data["timestamp"])
    
    join_cols = ["timestamp", "latitude", "longitude"]
    val_cols = [c for c in grib_data.columns if c not in join_cols and c not in df_main.columns]
    
    if val_cols:
        df_merged = pd.merge(df_main, grib_data[join_cols + val_cols].drop_duplicates(), on=join_cols, how="left")
        for c in val_cols:
            if pd.api.types.is_numeric_dtype(df_merged[c]):
                df_merged[c] = df_merged[c].fillna(df_merged[c].median())
                
        df_merged.to_parquet(primary_parquet)
        print(f"\n✅ SUCCESS: Integrated GRIB features {val_cols} into Parquet matrix!")
    else:
        print("\n⚠️ Features already merged in main matrix.")
else:
    print("\n⚠️ Skipping GRIB ingestion—continuing pipeline with existing 20 features.")

print("==============================================================")
