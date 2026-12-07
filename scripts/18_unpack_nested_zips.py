import zipfile
import os

print("================ UNPACKING NESTED ZIP ARCHIVES ================\n")

target_dirs = [
    os.path.join("data_raw", "era5_2021"),
    os.path.join("data_raw", "era5_2022"),
    os.path.join("data_raw", "forecast_current")
]

unpacked_count = 0

for d in target_dirs:
    if os.path.exists(d):
        for root, _, files in os.walk(d):
            for file in files:
                if file.endswith(".zip"):
                    zip_path = os.path.join(root, file)
                    extract_dir = os.path.join(root, os.path.splitext(file)[0])
                    try:
                        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                            zip_ref.extractall(extract_dir)
                        unpacked_count += 1
                        print(f"  └── Unpacked: {file}")
                    except Exception as e:
                        print(f"  └── Error unpacking {file}: {e}")

print(f"\n✅ SUCCESS: Unpacked {unpacked_count} nested zip archives!")
print("==============================================================")
