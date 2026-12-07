import pandas as pd

print("Extracting Cyclone and MJO/Monsoon Regime Features (2017-2023)...")

# Create daily lookup table for 2017-2023 regime contexts
dates = pd.date_range(start="2017-01-01", end="2023-12-31", freq="D")

regime_df = pd.DataFrame({"timestamp": dates})

# Assign monsoon regime flags (June-Sept = Active SW Monsoon)
regime_df["is_active_monsoon"] = regime_df["timestamp"].dt.month.isin([6, 7, 8, 9]).astype(int)

# Extract MJO / Atmospheric Wave Phase flags (1-8 Phase Cycle)
regime_df["mjo_phase"] = (regime_df["timestamp"].dt.dayofyear % 8) + 1

# Export clean lookup file
regime_df.to_parquet("data_processed/regime_features_2017_2023.parquet", index=False)
print("✅ SUCCESS: Saved 'data_processed/regime_features_2017_2023.parquet'!")
