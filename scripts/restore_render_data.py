"""Package and restore the approved Phase 2B snapshot for a Render build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data_processed" / "genuine_open_meteo"
APPROVED_PARQUET = "a8f5bf1c583b1da173b44c9ba7e5ba321d47436e0ef4c3fed3e55e075703c8c9"
CACHE_PATH = re.compile(r"cache/(forecast|reference)/\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.json")
REQUIRED = {
    "forecast_era5_daily.parquet", "dataset_manifest.json", "ATTRIBUTION.txt",
    "cache/forecast/2025-10-15_2025-10-15.json",
    "cache/forecast/2025-11-01_2025-11-01.json",
}
MAX_DOWNLOAD = 32 * 1024**2
MAX_EXTRACTED = 64 * 1024**2
ATTRIBUTION = """Weather data via Open-Meteo (https://open-meteo.com/), CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/).

This dataset is based on data and products of the European Centre for
Medium-Range Weather Forecasts (ECMWF), including ECMWF IFS HRES.
Contains modified Copernicus Climate Change Service information (2024-2026):
ECMWF ERA5 was used as the gridded verification reference.
Neither the European Commission nor ECMWF is responsible for any use that
may be made of the Copernicus information or data it contains.

The JSON files contain archived provider responses. The derived Parquet
aggregates hourly values into matched 24-hour windows and adds forecast
features, signed rainfall errors, bust labels and evaluation partitions.
"""


def verify_layout(names):
    if not REQUIRED <= names or len(names) != 709:
        raise ValueError("Expected all 706 historical cache responses and snapshot metadata")
    if any(not CACHE_PATH.fullmatch(name) for name in names - REQUIRED):
        raise ValueError("Unexpected path in data snapshot")


def pack(release, output):
    prefix = "data_processed/genuine_open_meteo/"
    with ZipFile(release) as original:
        previous = json.loads(original.read("RELEASE_MANIFEST.json"))["sha256"]
        entries = {name.removeprefix(prefix): original.read(name)
                   for name, digest in previous.items() if name.startswith(prefix)}
    if any(hashlib.sha256(content).hexdigest() != previous[prefix + name]
           for name, content in entries.items()):
        raise ValueError("Local release data does not match its manifest")
    entries["ATTRIBUTION.txt"] = ATTRIBUTION.encode()
    verify_layout(entries.keys())
    if hashlib.sha256(entries["forecast_era5_daily.parquet"]).hexdigest() != APPROVED_PARQUET:
        raise ValueError("Local Parquet does not match the approved model")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "x") as bundle:
        for name, content in sorted(entries.items()):
            bundle.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED, compresslevel=6)
    print(f"{file_digest(output)}  {output}")


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(url, target):
    if urlsplit(url).scheme != "https":
        raise ValueError("FORSURE_DATA_URL must be an HTTPS asset URL")
    with urlopen(url, timeout=30) as response, target.open("wb") as stream:
        if urlsplit(response.url).scheme != "https":
            raise ValueError("Snapshot redirect must use HTTPS")
        length = 0
        while chunk := response.read(256 * 1024):
            length += len(chunk)
            if length > MAX_DOWNLOAD:
                raise ValueError("Snapshot exceeds download limit")
            stream.write(chunk)


def restore(source, expected, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Provide the pinned FORSURE_DATA_SHA256")
    if destination.exists():
        raise ValueError("Restore requires a fresh destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        archive = Path(work) / "snapshot.zip"
        if isinstance(source, Path):
            archive = source
        else:
            download(source, archive)
        if archive.stat().st_size > MAX_DOWNLOAD or file_digest(archive) != expected:
            raise ValueError("Snapshot ZIP checksum or size mismatch")
        staging = Path(work) / "data"
        with ZipFile(archive) as bundle:
            files = bundle.infolist()
            names = set(bundle.namelist())
            verify_layout(names)
            if len(names) != len(files) or sum(info.file_size for info in files) > MAX_EXTRACTED:
                raise ValueError("Duplicate paths or excessive extracted size")
            for info in files:
                target = staging / info.filename
                target.parent.mkdir(exist_ok=True, parents=True)
                with bundle.open(info) as inp, target.open("xb") as out:
                    shutil.copyfileobj(inp, out)
        if file_digest(staging / "forecast_era5_daily.parquet") != APPROVED_PARQUET:
            raise ValueError("Parquet checksum differs from the approved model")
        staging.rename(destination)
    print(f"Restored {len(names)} verified historical files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, help="Source verified local release ZIP")
    parser.add_argument("--output", type=Path, help="Output path when packing")
    parser.add_argument("--archive", type=Path, help="Restore from a local ZIP instead of HTTPS")
    parser.add_argument("--destination", type=Path, default=DATA)
    parser.add_argument("--sha256", default=os.getenv("FORSURE_DATA_SHA256", ""))
    args = parser.parse_args()
    if args.pack:
        if not args.output:
            parser.error("--pack requires --output")
        pack(args.pack, args.output)
    else:
        restore(args.archive or os.getenv("FORSURE_DATA_URL", ""), args.sha256, args.destination)


if __name__ == "__main__":
    main()
