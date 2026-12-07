import xarray as xr
import pandas as pd

def process_netcdf_to_parquet(nc_file_path, output_parquet_path):
    print(f"Opening Raw Atmospheric Dataset: {nc_file_path}...")
    ds = xr.open_dataset(nc_file_path)
    
    # Slice to Indian Bounding Box (6°N–37°N, 68°E–97°E)
    ds_india = ds.sel(latitude=slice(37.0, 6.0), longitude=slice(68.0, 97.0))
    
    df = ds_india.to_dataframe().reset_index().dropna()
    df.to_parquet(output_parquet_path, index=False)
    print(f"✅ Saved clean parquet file to: {output_parquet_path}")

# Example usage when you place raw files in data_raw:
# process_netcdf_to_parquet("data_raw/era5_2021_2023.nc", "data_processed/era5_clean.parquet")
