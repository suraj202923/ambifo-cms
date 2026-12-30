import tempfile
import unittest
from pathlib import Path

from scripts import license_scan, secret_scan


class ScanTests(unittest.TestCase):
    def test_license_scan_covers_direct_requirements(self) -> None:
        rows, violations = license_scan.scan()
        names = {row["package"] for row in rows}
        self.assertIn("fastapi", names)
        self.assertIn("sqlalchemy", names)
        self.assertEqual(violations, [], f"License violations: {violations}")

    def test_secret_scan_detects_and_clears_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app").mkdir()
            source = root / "app" / "example.py"
            fake_key = "AKIA" + "IOSFODNN7EXAMPLE"
            source.write_text(f"key = '{fake_key}'\n", encoding="utf-8")
            self.assertTrue(secret_scan.scan(root))
            source.write_text("VALUE = 1\n", encoding="utf-8")
            self.assertEqual(secret_scan.scan(root), [])


if __name__ == "__main__":
    unittest.main()
