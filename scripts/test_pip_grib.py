"""Optional legacy GRIB diagnostic. Test collection never installs packages."""
from pathlib import Path
import unittest


class LegacyGribTest(unittest.TestCase):
    def test_read_first_grib_message(self):
        root = Path(__file__).resolve().parents[1] / "data_raw"
        sample = next(root.rglob("*.grib*"), None)
        if sample is None:
            self.skipTest("legacy local GRIB sample unavailable")
        try:
            import grib2io
        except ImportError:
            self.skipTest("optional grib2io decoder unavailable")
        with grib2io.open(str(sample)) as handle:
            self.assertGreater(len(handle), 0)
            self.assertGreater(handle[0].data.size, 0)


if __name__ == "__main__":
    unittest.main()
