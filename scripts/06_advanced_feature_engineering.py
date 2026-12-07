import pandas as pd
import numpy as np

print("Running Advanced Feature Engineering Pipeline...")

# Load cleaned 2017-2019 dataset
df = pd.read_parquet("data_processed/india_forecast_error_matrix_2017_2019.parquet")

# 1. Compute Daily Regional Baseline Stats for Spatial Anomalies
daily_stats = df.groupby('timestamp')['pressure_zscore'].transform('mean')
df['spatial_pressure_anomaly'] = df['pressure_zscore'] - daily_stats

# 2. Compute Rolling Rain Accumulation (3-day temporal memory proxy)
df = df.sort_values(by=['latitude', 'longitude', 'timestamp', 'lead_time_days'])
df['rain_3day_accum'] = df.groupby(['latitude', 'longitude'])['observed_rain'].transform(lambda x: x.rolling(3, min_periods=1).sum())

# 3. Forecast Error Growth Factor (Interaction Term)
df['error_growth_index'] = round(df['ensemble_spread'] * df['lead_time_days'], 3)

# Save augmented training matrix
output_path = "data_processed/india_forecast_error_matrix_2017_2019_augmented.parquet"
df.to_parquet(output_path, index=False)

print("✅ ADVANCED FEATURE ENGINEERING COMPLETE!")
print(f"📊 New Features Added: ['spatial_pressure_anomaly', 'rain_3day_accum', 'error_growth_index']")
print(f"📁 Saved Augmented Matrix to: '{output_path}'")
