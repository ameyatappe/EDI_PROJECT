import os
import glob
import pandas as pd
import eccodes

print("================ STEP 1 & 2: RAW DECODING (eccodes) ================\n")

# 1. Scan and parse GRIB forecast files
grib_files = glob.glob("data_raw/**/*.grib*", recursive=True)
print(f"📦 Discovered {len(grib_files)} GRIB files in 'data_raw/'.")

if grib_files:
    sample_grib = grib_files[0]
    print(f"\n📂 Decoding Sample GRIB: {os.path.basename(sample_grib)}")
    
    with open(sample_grib, 'rb') as f:
        gid = eccodes.codes_grib_new_from_file(f)
        if gid is not None:
            # Extract header attributes
            var_name = eccodes.codes_get(gid, 'shortName')
            full_name = eccodes.codes_get(gid, 'name')
            units = eccodes.codes_get(gid, 'units')
            valid_date = eccodes.codes_get(gid, 'validityDate')
            valid_time = eccodes.codes_get(gid, 'validityTime')
            
            # Extract grid dimensions
            Ni = eccodes.codes_get(gid, 'Ni')
            Nj = eccodes.codes_get(gid, 'Nj')
            
            print(f"   • Variable    : {var_name} ({full_name})")
            print(f"   • Units       : {units}")
            print(f"   • Valid Timestamp : {valid_date} {valid_time:04d} UTC")
            print(f"   • Grid Dimensions : {Ni} x {Nj} ({Ni * Nj:,} grid points)")
            
            eccodes.codes_release(gid)
        else:
            print("⚠️ Failed to parse GRIB message handle.")

# 2. Inspect IMD Rain Observation CSV
print("\n---------------- DECODING OBSERVED IMD CSV ----------------")
imd_path = "data_raw/rain_2017_2023.csv"
if os.path.exists(imd_path):
    df_imd = pd.read_csv(imd_path, nrows=1000)
    print(f"📄 File: {os.path.basename(imd_path)}")
    print(f"   • Columns ({len(df_imd.columns)}): {list(df_imd.columns)}")
    
    # Filter valid non-missing rows (> 0.0 mm)
    valid_df = df_imd[df_imd['rain'] >= 0.0]
    print(f"   • Sample Valid Observations:\n{valid_df.head().to_string(index=False)}")

print("\n=========================================================================")
