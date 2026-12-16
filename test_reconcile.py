"""Spokane revenue aggregates are numerical test inputs only, never customer transactions."""

import csv
import io
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import reconcile


ROOT = Path(__file__).resolve().parent
HEADERS = {
    path.stem: next(csv.reader(path.read_text(encoding="utf-8").splitlines()))
    for path in (ROOT / "templates").glob("*.csv")
}
with (ROOT / "data/spokane/concerts.csv").open(encoding="utf-8", newline="") as source:
    CONCERTS = list(csv.DictReader(source))
CALENDAR = [(row["event_name"], row["event_date"]) for row in CONCERTS]


def revenue_lines():
    # The source column identifies a line within its event and channel.
    return [
        dict(event_id=row["event_name"], channel=column.removesuffix("_usd"),
             txn_id=column, kind="sale", cents=str(int(row[column]) * 100), refund_of="")
        for row in CONCERTS
        for column in ("concessions_usd", "merchandise_usd")
    ]


class ProjectTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.inputs = self.root / "venue's CSV files [1]"
        self.inputs.mkdir()
        for name in ("macros", "models", "tests"):
            shutil.copytree(ROOT / name, self.root / name)
        for name in ("reconcile.py", "dbt_project.yml", "profiles.yml"):
            shutil.copy(ROOT / name, self.root)
        self.write_csv("events", CALENDAR)
        self.write_csv("sales")

    def write_csv(self, name, rows=(), header=None):
        with (self.inputs / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(HEADERS[name] if header is None else header)
            writer.writerows(rows)

    def write_lines(self, lines):
        self.write_csv("sales", ([line[key] for key in HEADERS["sales"]] for line in lines))

    def run_reconcile(self, *args):
        return subprocess.run(
            [sys.executable, "reconcile.py", "--input-dir", self.inputs, *args],
            cwd=self.root, capture_output=True,
        )

    def assert_report(self, payload, *, with_lines, loyalty):
        rows = csv.reader(io.StringIO(payload.decode("utf-8")))
        self.assertEqual(next(rows), [
            "event_id", "event_date", "ticketing_cents", "concessions_cents",
            "merchandise_cents", "net_cents", "members", "points",
        ])
        expected = []
        for row in sorted(CONCERTS, key=lambda r: r["event_name"]):
            food = int(row["concessions_usd"]) * 100 if with_lines else 0
            merch = int(row["merchandise_usd"]) * 100 if with_lines else 0
            expected.append([
                row["event_name"], row["event_date"], "0", str(food), str(merch),
                str(food + merch), *loyalty,
            ])
        self.assertEqual(len(expected), 16)
        self.assertEqual(list(rows), expected)


class ReconcileTest(ProjectTest):
    def test_report(self):
        lines = revenue_lines()
        self.write_lines(lines + lines)
        run = self.run_reconcile()
        self.assertEqual(run.returncode, 0, run.stderr.decode())
        self.assertTrue((self.root / "arena.duckdb").is_file())
        self.assert_report(run.stdout, with_lines=True, loyalty=("", ""))

    def test_gold_only(self):
        try:
            import azure.identity
            import azure.storage.blob
        except ModuleNotFoundError as exc:
            self.skipTest(f"install azure.txt for upload tests ({exc})")

        payload = (ROOT / "reports/concert_ranking.csv").read_bytes()
        with patch.object(azure.identity, "DefaultAzureCredential") as credential, \
                patch.object(azure.storage.blob, "BlobClient") as client:
            for account, container in [("UPPER", "private"), ("example123", "bad--name")]:
                with self.assertRaises(ValueError):
                    reconcile.upload(account, container, payload)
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
