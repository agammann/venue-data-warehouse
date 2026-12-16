import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class InputTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ("data", "models", "tests"):
            shutil.copytree(name, self.root / name)
        for name in ("demo.py", "dbt_project.yml", "profiles.yml"):
            shutil.copy(name, self.root)

    def run_demo(self, *args):
        return subprocess.run(
            [sys.executable, "demo.py", *args], cwd=self.root, capture_output=True
        )

    def assert_rejected(self, *checks, args=(), status="fail"):
        run = self.run_demo(*args)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, b"")
        results = json.loads((self.root / "target/run_results.json").read_text())
        failed = {r["unique_id"].split(".")[2] for r in results["results"]
                  if r["status"] == status}
        self.assertTrue(set(checks) <= failed, run.stderr.decode())

    def test_reject_bad_batch(self):
        with (self.root / "data/sales.csv").open("a") as f:
            print("HL-01,ticketing,T1,sale,7000,", file=f)
            print("HL-02,ticketing,R2,refund,1,T2", file=f)
            print("HL-01,concessions,C3,sale,1.5,", file=f)
        with (self.root / "data/loyalty.csv").open("a") as f:
            print("HL-99,A4,L1,40", file=f)
        self.assert_rejected("sales_grain", "refunds", "sales_input", "loyalty_input")

    def test_malformed_date(self):
        events = self.root / "data/events.csv"
        events.write_text(events.read_text().replace("06-01", "06-01junk"))
        self.assert_rejected("events")

    def test_junk_before_header(self):
        sales = self.root / "data/sales.csv"
        sales.write_text("junk\n" + sales.read_text())
        self.assert_rejected("bronze_sales", status="error")

    def test_extra_event_preserves_last_report(self):
        good = self.run_demo()
        self.assertEqual(good.returncode, 0, good.stderr.decode())
        self.assertTrue(good.stdout)
        path = self.root / "report.csv"
        path.write_bytes(b"old")
        with path.open("rb") as old:
            run = self.run_demo("--output", path)
            self.assertEqual(run.returncode, 0, run.stderr.decode())
            self.assertEqual(run.stdout, b"")
            self.assertEqual(old.read(), b"old")  # Replaced, not truncated in place.
        self.assertEqual(path.read_bytes(), good.stdout)

        with (self.root / "data/events.csv").open("a") as f:
            print("HL-03,2026-06-03", file=f)
        self.assert_rejected("fixture", args=("--output", path))
        self.assertEqual(path.read_bytes(), good.stdout)
