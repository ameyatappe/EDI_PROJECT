import pandas as pd

train_df = pd.read_parquet("data_processed/india_forecast_error_matrix_2017_2019.parquet")
test_df = pd.read_parquet("data_processed/india_forecast_error_matrix_2021_2023.parquet")
regime_df = pd.read_parquet("data_processed/regime_features_2017_2023.parquet")

print("================ DATASET AUDIT REPORT ================")
print(f"📁 Training Set (2017-2019): {len(train_df):,} rows | Nulls: {train_df.isnull().sum().sum()}")
print(f"📁 Test Set (2021-2023):     {len(test_df):,} rows | Nulls: {test_df.isnull().sum().sum()}")
print(f"📁 Regime Table (2017-2023): {len(regime_df):,} rows | Nulls: {regime_df.isnull().sum().sum()}")
print(f"\n📊 Training Bust Rate (>25mm error): {train_df['is_bust'].mean() * 100:.2f}%")
print(f"📊 Test Bust Rate (>25mm error):     {test_df['is_bust'].mean() * 100:.2f}%")
print("======================================================")
