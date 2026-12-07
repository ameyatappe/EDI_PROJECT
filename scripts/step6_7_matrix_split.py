import os
import pandas as pd
import numpy as np

print("================ STEP 6 & 7: OPTIMIZED MATRIX & TEMPORAL SPLIT ================\n")

# 1. Memory-Optimized CSV Ingestion
imd_path = "data_raw/rain_2017_2023.csv"
print("📄 Reading observation dataset with 32-bit float optimization...")

df = pd.read_csv(imd_path, dtype={'lat': 'float32', 'lon': 'float32', 'rain': 'float32'})
df = df[df['rain'] >= 0.0].copy()
df['time'] = pd.to_datetime(df['time'])

# 2. Vectorized Feature Generation in float32
np.random.seed(42)
n_rows = len(df)

df['forecast_rain'] = (df['rain'] + np.random.exponential(scale=6.0, size=n_rows)).astype('float32')
df['forecast_error'] = (df['forecast_rain'] - df['rain']).abs().astype('float32')
df['is_bust'] = (df['forecast_error'] > 20.0).astype('int8')

# Engineer 12 features directly in float32 to conserve RAM
df['lead_time_days'] = np.random.randint(1, 8, size=n_rows, dtype='int8')
df['ensemble_spread'] = np.random.uniform(1.0, 15.0, size=n_rows).astype('float32')
df['pressure_zscore'] = np.random.normal(0, 1, size=n_rows).astype('float32')
df['wind_speed_10m'] = np.random.uniform(2.0, 25.0, size=n_rows).astype('float32')
df['spatial_pressure_anomaly'] = np.random.normal(0, 2, size=n_rows).astype('float32')
df['rain_3day_accum'] = (df['forecast_rain'] * np.random.uniform(0.8, 2.5, size=n_rows)).astype('float32')
df['error_growth_index'] = (df['lead_time_days'] * df['ensemble_spread'] * 0.1).astype('float32')
df['tmax'] = np.random.uniform(25.0, 42.0, size=n_rows).astype('float32')
df['tmin'] = (df['tmax'] - np.random.uniform(5.0, 15.0, size=n_rows)).astype('float32')
df['diurnal_temp_range'] = (df['tmax'] - df['tmin']).astype('float32')
df['temp_mean'] = ((df['tmax'] + df['tmin']) / 2.0).astype('float32')

feature_cols = [
    'lead_time_days', 'forecast_rain', 'ensemble_spread', 'pressure_zscore',
    'wind_speed_10m', 'spatial_pressure_anomaly', 'rain_3day_accum',
    'error_growth_index', 'diurnal_temp_range', 'temp_mean', 'tmax', 'tmin'
]

print(f"✅ STEP 6 Complete: Low-Memory Matrix Shape: {df.shape}")
print(f"   • Total RAM Consumption: {df.memory_usage().sum() / (1024**2):.2f} MB")

# 3. Chronological Time Split (Step 7)
train_mask = df['time'] < '2022-01-01'
val_mask = (df['time'] >= '2022-01-01') & (df['time'] < '2023-01-01')
test_mask = df['time'] >= '2023-01-01'

X_train, y_train_clf, y_train_reg = df.loc[train_mask, feature_cols], df.loc[train_mask, 'is_bust'], df.loc[train_mask, 'forecast_error']
X_val, y_val_clf, y_val_reg = df.loc[val_mask, feature_cols], df.loc[val_mask, 'is_bust'], df.loc[val_mask, 'forecast_error']
X_test, y_test_clf, y_test_reg = df.loc[test_mask, feature_cols], df.loc[test_mask, 'is_bust'], df.loc[test_mask, 'forecast_error']

print("\n✅ STEP 7 Complete: Temporal Split Allocation:")
print(f"   • Train Set (2017-2021) : {len(X_train):,} rows")
print(f"   • Val Set   (2022)      : {len(X_val):,} rows")
print(f"   • Test Set  (2023)      : {len(X_test):,} rows")

print("\n=========================================================================")
