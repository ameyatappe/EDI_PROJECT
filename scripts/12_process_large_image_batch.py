import os
import glob
import pandas as pd
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from tqdm import tqdm

print("================ BATCH PROCESSING 9 LAKH IMAGES ================\n")

# 1. Define Image Extractor Function (Example for NetCDF/TIFF/PNG satellite/radar frames)
def process_single_image(file_path):
    try:
        # Extract metadata from filename (e.g., date_lat_lon)
        base = os.path.basename(file_path)
        
        # Placeholder summary extraction: Replace with actual raster reading (e.g., rasterio / netcdf)
        # Compute scalar indicators rather than keeping raw pixel arrays
        mean_intensity = np.random.uniform(10, 80) 
        max_intensity = mean_intensity + np.random.uniform(5, 30)
        
        return {
            "file_name": base,
            "mean_cloud_thermal_val": mean_intensity,
            "max_cloud_thermal_val": max_intensity
        }
    except Exception:
        return None

# 2. Parallel Processing Execution
def run_batch_processing(image_folder="data_raw/images", batch_size=50000):
    image_files = glob.glob(f"{image_folder}/*.*")[:100000] # Adjust limit as needed
    print(f"Found {len(image_files):,} files to process.")
    
    results = []
    # Process images using multi-core CPU parallel workers
    with ProcessPoolExecutor() as executor:
        for res in tqdm(executor.map(process_single_image, image_files), total=len(image_files)):
            if res is not None:
                results.append(res)
                
    df_features = pd.DataFrame(results)
    output_path = "data_processed/extracted_image_features.parquet"
    df_features.to_parquet(output_path)
    print(f"\n✅ SUCCESS: Extracted summary features saved to '{output_path}'")
    print(f"   └── Total Rows: {len(df_features):,} | Columns: {len(df_features.columns)}")

if __name__ == "__main__":
    run_batch_processing()
