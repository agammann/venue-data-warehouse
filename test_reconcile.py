from importlib.util import find_spec
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import reconcile


class ProjectTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.inputs = self.root / "venue's CSV files [1]"
        shutil.copytree("unit_fixtures", self.inputs)
        for name in ("macros", "models", "tests"):
            shutil.copytree(name, self.root / name)
        for name in ("reconcile.py", "dbt_project.yml", "profiles.yml"):
            shutil.copy(name, self.root)

    def run_reconcile(self, *args):
        return subprocess.run(
            [sys.executable, "reconcile.py", "--input-dir", self.inputs, *args],
            cwd=self.root, capture_output=True,
        )


class ReconcileTest(ProjectTest):
    def test_report(self):
        run = self.run_reconcile()
        self.assertEqual(run.returncode, 0, run.stderr.decode())
        self.assertEqual(run.stdout, b"""event_id,event_date,ticketing_cents,concessions_cents,merchandise_cents,net_cents,members,points
HL-01,2026-06-01,12000,1750,2400,16150,2,120
HL-02,2026-06-02,9000,1900,0,10900,1,90
""")

    @unittest.skipUnless(find_spec("azure"), "install azure.txt for upload tests")
    @patch("azure.identity.DefaultAzureCredential")
    @patch("azure.storage.blob.BlobClient")
    def test_gold_only(self, client, credential):
        payload = b"summary"
        reconcile.upload("example123", "private", payload)
        credential.assert_called_once_with()
        client.assert_called_once_with(
            account_url="https://example123.blob.core.windows.net",
            container_name="private",
            blob_name="gold/event_summary.csv",
            credential=credential.return_value.__enter__.return_value,
        )
        blob = client.return_value.__enter__.return_value
        blob.upload_blob.assert_called_once_with(payload, overwrite=False)
