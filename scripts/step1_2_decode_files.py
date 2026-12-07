import os
import glob
import pandas as pd
import xarray as xr

print("================ STEP 1 & 2: RAW FILE DECODING & DIMENSIONS ================\n")

raw_dir = "data_raw"

# Search for all candidate forecast and observation files
nc_files = glob.glob(os.path.join(raw_dir, "**", "*.nc"), recursive=True)
grib_files = glob.glob(os.path.join(raw_dir, "**", "*.grib*"), recursive=True)
csv_files = glob.glob(os.path.join(raw_dir, "**", "*.csv"), recursive=True)

print(f"📦 Files Discovered:")
print(f"   • NetCDF (.nc): {len(nc_files)}")
print(f"   • GRIB (.grib/.grib2): {len(grib_files)}")
print(f"   • CSV (.csv): {len(csv_files)}\n")

print("---------------- DECODING FORECAST ARCHIVES ----------------")
forecast_candidates = nc_files + grib_files

if not forecast_candidates:
    print("⚠️ No .nc or .grib files directly found in root data_raw/. Checking CSVs for forecast streams...")

for fpath in forecast_candidates[:5]:
    fname = os.path.basename(fpath)
    size_mb = os.path.getsize(fpath) / (1024 * 1024)
    print(f"\n📂 File: {fname} ({size_mb:.2f} MB)")
    
    try:
        if fpath.endswith('.nc'):
            ds = xr.open_dataset(fpath)
            print(f"   • Engine: NetCDF4 / Xarray")
            print(f"   • Dimensions: {dict(ds.sizes)}")
            print(f"   • Variables: {list(ds.data_vars.keys())}")
            ds.close()
        else:
            # Handle GRIB via xarray + cfgrib/eccodes
            ds = xr.open_dataset(fpath, engine='cfgrib')
            print(f"   • Engine: CFGRIB / Xarray")
            print(f"   • Dimensions: {dict(ds.sizes)}")
            print(f"   • Variables: {list(ds.data_vars.keys())}")
            ds.close()
    except Exception as e:
        print(f"   ⚠️ Parsing Notice: {e}")

print("\n---------------- DECODING OBSERVED IMD CSVs ----------------")
for csv in csv_files:
    fname = os.path.basename(csv)
    if any(k in fname.lower() for k in ["rain", "imd", "obs"]):
        df_stub = pd.read_csv(csv, nrows=5)
        print(f"\n📄 File: {fname}")
        print(f"   • Columns ({len(df_stub.columns)}): {list(df_stub.columns)}")
        print(f"   • Sample Rows:\n{df_stub.to_string(index=False)}")

print("\n=========================================================================")
