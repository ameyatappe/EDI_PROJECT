import os
import glob
import struct
import pandas as pd

print("================ STEP 1 & 2: NATIVE GRIB2 BINARY DECODER ================\n")

grib_files = glob.glob("data_raw/**/*.grib*", recursive=True)
print(f"📦 Discovered {len(grib_files)} GRIB files in 'data_raw/'.")

def parse_grib2_sections(filepath):
    """Decodes GRIB2 section headers natively using struct binary unpacking."""
    with open(filepath, 'rb') as f:
        data = f.read(2048) # Read first 2KB for section headers
        
    if not data.startswith(b'GRIB'):
        print("❌ Not a valid GRIB file format.")
        return None
        
    edition = data[7]
    file_len = struct.unpack('>Q', data[8:16])[0]
    
    print(f"   • Format      : GRIB Edition {edition}")
    print(f"   • File Size   : {os.path.getsize(filepath) / (1024*1024):.2f} MB")
    print(f"   • Message Len : {file_len:,} bytes")
    
    # Simple check for Section 1 (Identification) & Section 3 (Grid Definition)
    pos = 16
    sec_num = 0
    headers = {}
    
    while pos < len(data) - 4:
        sec_len = struct.unpack('>I', data[pos:pos+4])[0]
        if sec_len == 0:
            break
        sec_num = data[pos+4]
        
        if sec_num == 1:  # Identification section
            year, month, day, hour = struct.unpack('>HBBB', data[pos+12:pos+17])
            headers['ref_time'] = f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:00 UTC"
        elif sec_num == 3:  # Grid definition section
            num_points = struct.unpack('>I', data[pos+6:pos+10])[0]
            ni = struct.unpack('>I', data[pos+30:pos+34])[0]
            nj = struct.unpack('>I', data[pos+34:pos+38])[0]
            headers['grid_shape'] = (nj, ni)
            headers['total_points'] = num_points
            
        pos += sec_len
        if data[pos:pos+4] == b'7777':  # End section
            break
            
    return headers

if grib_files:
    sample_grib = grib_files[0]
    print(f"\n📂 Parsing Sample: {os.path.basename(sample_grib)}")
    info = parse_grib2_sections(sample_grib)
    if info:
        print(f"   • Reference Date : {info.get('ref_time', 'N/A')}")
        print(f"   • Grid Dimensions: {info.get('grid_shape', 'N/A')} ({info.get('total_points', 0):,} grid points)")

print("\n---------------- IMD OBSERVED RAINFALL AUDIT ----------------")
imd_path = "data_raw/rain_2017_2023.csv"
if os.path.exists(imd_path):
    df_imd = pd.read_csv(imd_path, nrows=1000)
    valid_df = df_imd[df_imd['rain'] >= 0.0]
    print(f"📄 File: {os.path.basename(imd_path)}")
    print(f"   • Sample Valid IMD Rainfall Rows:\n{valid_df.head().to_string(index=False)}")

print("\n=========================================================================")
