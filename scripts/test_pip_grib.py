import os
import sys

print("================ TESTING NATIVE PIP GRIB EXTRACTION ================\n")

# Attempt to install pure-python or wheel-backed GRIB decoders
try:
    import grib2io
    print("✅ 'grib2io' is ready.")
except ImportError:
    print("Installing 'grib2io' via pip...")
    os.system(f"{sys.executable} -m pip install grib2io")

import glob
grib_files = glob.glob("data_raw/**/*.grib*", recursive=True)
print(f"Found {len(grib_files)} GRIB files in 'data_raw/'.")

if grib_files:
    sample = grib_files[0]
    print(f"\nOpening sample: {os.path.basename(sample)}")
    try:
        import grib2io
        gfile = grib2io.open(sample)
        print(f"Total GRIB2 Messages: {len(gfile)}")
        msg = gfile[0]
        print(f"Variable   : {msg.shortName} ({msg.name})")
        print(f"Valid Time : {msg.validTime}")
        print(f"Grid Shape : {msg.data.shape}")
        gfile.close()
        print("\n✅ Native GRIB2 extraction succeeded!")
    except Exception as e:
        print(f"⚠️ Extraction error: {e}")

print("\n===================================================================")
