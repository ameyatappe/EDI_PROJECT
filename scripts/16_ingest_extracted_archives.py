import pandas as pd
import numpy as np
import os
import glob

print("================ PROCESSING & MERGING EXTRACTED DATASETS ================\n")

primary_parquet = os.path.join("data_processed", "india_forecast_error_matrix_2017_2019_augmented.parquet")

if not os.path.exists(primary_parquet):
    print(f"❌ Error: Could not find primary matrix at {primary_parquet}")
    exit()

df_main = pd.read_parquet(primary_parquet)
print(f"1. Base Parquet matrix loaded: {len(df_main):,} rows | {len(df_main.columns)} columns")

# Locate CSVs or Parquets inside extracted directories
extracted_dirs = [
    os.path.join("data_raw", "era5_2021"),
    os.path.join("data_raw", "era5_2022"),
    os.path.join("data_raw", "forecast_current")
]

extracted_files = []
for d in extracted_dirs:
    if os.path.exists(d):
        extracted_files.extend(glob.glob(os.path.join(d, "**", "*.csv"), recursive=True))
        extracted_files.extend(glob.glob(os.path.join(d, "**", "*.parquet"), recursive=True))

print(f"2. Found {len(extracted_files)} extracted data files across new directories.")

if len(extracted_files) > 0:
    dfs = []
    for f in extracted_files:
        try:
            if f.endswith('.csv'):
                sub_df = pd.read_csv(f)
            else:
                sub_df = pd.read_parquet(f)
            dfs.append(sub_df)
            print(f"   └── Loaded: {os.path.basename(f)} ({len(sub_df):,} rows)")
        except Exception as e:
            print(f"   └── Skipping {os.path.basename(f)} due to error: {e}")
            
    if dfs:
        new_data = pd.concat(dfs, ignore_index=True)
        
        # Standardize coordinate and date columns
        rename_map = {}
        for col in new_data.columns:
            if col.lower() in ["time", "valid_time", "date"]:
                rename_map[col] = "timestamp"
            elif col.lower() in ["lat", "latitudes"]:
                rename_map[col] = "latitude"
            elif col.lower() in ["lon", "longitudes"]:
                rename_map[col] = "longitude"
                
        new_data = new_data.rename(columns=rename_map)
        
        if "timestamp" in new_data.columns and "latitude" in new_data.columns and "longitude" in new_data.columns:
            df_main["timestamp"] = pd.to_datetime(df_main["timestamp"])
            new_data["timestamp"] = pd.to_datetime(new_data["timestamp"])
            
            # Identify new feature columns to merge
            join_cols = ["timestamp", "latitude", "longitude"]
            val_cols = [c for c in new_data.columns if c not in join_cols and c not in df_main.columns]
            
            if val_cols:
                print(f"\n3. Merging new feature columns: {val_cols}")
                df_merged = pd.merge(
                    df_main,
                    new_data[join_cols + val_cols].drop_duplicates(),
                    on=join_cols,
                    how="left"
                )
                
                for c in val_cols:
                    if pd.api.types.is_numeric_dtype(df_merged[c]):
                        df_merged[c] = df_merged[c].fillna(df_merged[c].median())
                        
                df_merged.to_parquet(primary_parquet)
                print(f"\n✅ SUCCESS: Updated '{primary_parquet}' ({len(df_merged):,} rows | {len(df_merged.columns)} cols)!")
            else:
                print("\n⚠️ No new non-duplicate feature columns found to merge.")
        else:
            print("\n⚠️ Extraction files missing required join keys ('timestamp', 'latitude', 'longitude').")
else:
    print("\n⚠️ No CSV or Parquet files found inside extracted folders.")

print("==============================================================")
