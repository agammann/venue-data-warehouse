import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class InputTest(unittest.TestCase):
    def test_reject_bad_batch(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("data", "models", "tests"):
                shutil.copytree(name, root / name)
            for name in ("demo.py", "dbt_project.yml", "profiles.yml"):
                shutil.copy(name, root)
            with (root / "data/sales.csv").open("a") as f:
                print("HL-01,ticketing,T1,sale,7000,", file=f)
                print("HL-02,ticketing,R2,refund,1,T2", file=f)
                print("HL-01,concessions,C3,sale,1.5,", file=f)
            with (root / "data/loyalty.csv").open("a") as f:
                print("HL-99,A4,L1,40", file=f)
            run = subprocess.run(
                [sys.executable, "demo.py"], cwd=root, capture_output=True
            )
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(run.stdout, b"")
            results = json.loads((root / "target/run_results.json").read_text())
            failed = {r["unique_id"].split(".")[2] for r in results["results"]
                      if r["status"] == "fail"}
            self.assertTrue({"sales_grain", "refunds", "sales_input", "loyalty_input"}
                            <= failed, run.stderr.decode())
