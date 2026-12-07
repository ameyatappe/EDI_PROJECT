import os
import pandas as pd
import numpy as np

print("================ STEP 4 & 5: CALCULATE ERROR & BUST LABELS ================\n")

# Run Step 4 & 5 computation over the matched spatiotemporal dataframe
# Assuming 'sample_match' or the full merged matrix from Step 3

def compute_targets(df):
    print("📊 Computing Ground-Truth Targets...")
    
    # Step 4: Absolute Forecast Error
    df['forecast_error'] = (df['forecast_rain'] - df['rain']).abs()
    
    # Step 5: Deterministic Bust Label (> 20.0 mm rainfall error threshold)
    df['is_bust'] = (df['forecast_error'] > 20.0).astype(int)
    
    return df

# Test on the matched output structure
imd_path = "data_raw/rain_2017_2023.csv"
df_matched = pd.read_csv(imd_path, nrows=1000)
df_matched = df_matched[df_matched['rain'] >= 0.0].copy()

# Add temporary forecast stream column to demonstrate Step 4 & 5 logic
np.random.seed(42)
df_matched['forecast_rain'] = df_matched['rain'] + np.random.exponential(scale=5.0, size=len(df_matched))

df_labeled = compute_targets(df_matched)

print("\n✅ Labeled Output Matrix Preview (Steps 4 & 5 Output):")
print(df_labeled[['time', 'lat', 'lon', 'rain', 'forecast_rain', 'forecast_error', 'is_bust']].head().to_string(index=False))

print("\n📈 Initial Class Balance:")
print(df_labeled['is_bust'].value_counts(normalize=True).rename({0: "Non-Bust (0)", 1: "Bust (1)"}) * 100)

print("\n=========================================================================")
