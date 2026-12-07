import os

print("================ INSPECTING EXTRACTED FILES ================\n")

target_dirs = [
    os.path.join("data_raw", "era5_2021"),
    os.path.join("data_raw", "era5_2022"),
    os.path.join("data_raw", "forecast_current")
]

found_extensions = {}

for d in target_dirs:
    if os.path.exists(d):
        print(f"Scanning directory: {d}")
        for root, _, files in os.walk(d):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                found_extensions[ext] = found_extensions.get(ext, 0) + 1

print("\nFound File Extensions across extracted archives:")
for ext, count in found_extensions.items():
    print(f"  └── {ext if ext else '[No Extension]'}: {count} files")

print("\n==============================================================")
