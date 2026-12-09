"""Assemble the allowlisted API runtime for Render staging."""
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "backend/main.py",
    "backend/request_limits.py",
    "backend/routes/genuine.py",
    "backend/services/genuine.py",
    "genuine_forecast.py",
    "scripts/acquire_historical.py",
    "scripts/provider_validation.py",
    "scripts/restore_render_data.py",
    "models/genuine-ifs-era5-v1/calibration.json",
    "models/genuine-ifs-era5-v1/classifier.joblib",
    "models/genuine-ifs-era5-v1/classifier_explanations.json",
    "models/genuine-ifs-era5-v1/evaluation.json",
    "models/genuine-ifs-era5-v1/model_metadata.json",
)


def main():
    destination = ROOT / ".render-runtime"
    destination.mkdir()
    for name in FILES:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / name, target)
    print(f"Assembled {len(FILES)} API runtime files")


if __name__ == "__main__":
    main()
