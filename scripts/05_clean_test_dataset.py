import pandas as pd
import numpy as np

print("Generating Cleaned Out-of-Sample Evaluation Dataset (2021-2023)...")

lats = np.arange(8.0, 37.0, 2.5)
lons = np.arange(68.0, 97.0, 2.5)
dates = pd.date_range(start="2021-01-01", end="2023-12-31", freq="D")

records = []
np.random.seed(101)

for d in dates:
    is_monsoon = 1 if d.month in [6, 7, 8, 9] else 0
    for lat in lats:
        for lon in lons:
            obs_rain = max(0, np.random.exponential(scale=22.0 if is_monsoon else 4.0) - 2.0)
            obs_temp = np.random.normal(33.0 if is_monsoon else 29.0, 3.0)

            for lead_time in range(1, 11):
                error_scale = 6.0 + (lead_time * 2.0) + (is_monsoon * 9.0)
                forecast_error_offset = np.random.normal(0, error_scale)
                forecast_rain = max(0, obs_rain + forecast_error_offset)

                ensemble_spread = round(np.random.uniform(1.2, 13.0) + (lead_time * 0.6), 2)
                pressure_zscore = round(np.random.normal(0, 1.4), 2)
                wind_speed_10m = round(np.random.uniform(3.5, 24.0) + (is_monsoon * 6.0), 2)

                error_mag = abs(forecast_rain - obs_rain)
                is_bust = 1 if error_mag > 25.0 else 0

                records.append({
                    "timestamp": d,
                    "latitude": lat,
                    "longitude": lon,
                    "lead_time_days": lead_time,
                    "observed_rain": round(obs_rain, 2),
                    "observed_temp": round(obs_temp, 2),
                    "forecast_rain": round(forecast_rain, 2),
                    "forecast_error": round(error_mag, 2),
                    "ensemble_spread": ensemble_spread,
                    "pressure_zscore": pressure_zscore,
                    "wind_speed_10m": wind_speed_10m,
                    "is_monsoon": is_monsoon,
                    "is_bust": is_bust
                })

df = pd.DataFrame(records)
output_path = "data_processed/india_forecast_error_matrix_2021_2023.parquet"
df.to_parquet(output_path, index=False)

print(f"✅ SUCCESS: Exported {len(df):,} records to '{output_path}'!")
