import csv
import io
import json
import subprocess
import sys

from test_reconcile import ProjectTest


class InputTest(ProjectTest):
    def assert_rejected(self, *checks, args=()):
        run = self.run_reconcile(*args)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, b"")
        if checks:
            results = json.loads((self.root / "target/run_results.json").read_text())
            failed = {r["unique_id"].split(".")[2]: r["failures"]
                      for r in results["results"] if r["status"] == "fail"}
            self.assertTrue(set(checks) <= failed.keys(), run.stderr.decode())
            return failed
        self.assertIn(b"error:", run.stderr)

    def report_rows(self):
        run = self.run_reconcile()
        self.assertEqual(run.returncode, 0, run.stderr.decode())
        return list(csv.reader(io.StringIO(run.stdout.decode())))[1:]

    def test_input_required(self):
        run = subprocess.run([sys.executable, "reconcile.py"], cwd=self.root, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"--input-dir", run.stderr)

    def test_new_events(self):
        (self.inputs / "events.csv").write_text(
            'event_id,event_date\n001,2025-03-01\n1,2025-03-01\n'
            '"Show, A",2025-03-02\n"show, A",2025-03-03\n'
        )
        (self.inputs / "sales.csv").write_text(
            'event_id,channel,txn_id,kind,cents,refund_of\n'
            '001,ticketing,01,sale,800,\n001,ticketing,1,sale,800,\n'
            '"show, A",merchandise,t-1.a,sale,450,\n'
            '"show, A",merchandise,R/1,refund,50,t-1.a\n'
            '"show, A",merchandise,R/1,refund,50,t-1.a\n'
        )
        (self.inputs / "loyalty.csv").write_text(
            'event_id,activity_id,member_id,points\n'
            '001,a-1,m:1,15\n001,A-1,M:1,-15\n001,A-1,M:1,-15\n'
        )
        self.assertEqual(self.report_rows(), [
            ["001", "2025-03-01", "1600", "0", "0", "1600", "2", "0"],
            ["1", "2025-03-01", "0", "0", "0", "0", "0", "0"],
            ["Show, A", "2025-03-02", "0", "0", "0", "0", "0", "0"],
            ["show, A", "2025-03-03", "0", "0", "400", "400", "0", "0"],
        ])

    def test_optional_loyalty(self):
        loyalty = self.inputs / "loyalty.csv"
        header = loyalty.read_text().splitlines()[0]
        self.assertEqual(self.report_rows()[0][-2:], ["2", "120"])
        loyalty.unlink()
        rows = self.report_rows()
        self.assertEqual([r[-3:] for r in rows], [["16150", "", ""], ["10900", "", ""]])
        loyalty.write_text(header + "\n")
        self.assertEqual([r[-2:] for r in self.report_rows()], [["0", "0"], ["0", "0"]])

    def test_reject_bad_batch(self):
        with (self.inputs / "sales.csv").open("a") as f:
            print("HL-01,ticketing,T1,sale,7000,", file=f)
            print("HL-02,ticketing,R2,refund,1,T2", file=f)  # Cumulative over-refund.
            print("HL-01,concessions,R3,refund,1,T1", file=f)  # Wrong channel.
            print("HL-01,concessions,C3,sale,1.5,", file=f)
            print("unknown,concessions,C4,sale,1,", file=f)
        with (self.inputs / "loyalty.csv").open("a") as f:
            print("HL-99,A4,L1,40", file=f)
            print("HL-01,A1,L1,10", file=f)
        failed = self.assert_rejected("sales_grain", "refunds", "sales_input",
                                      "loyalty_input", "loyalty_grain")
        self.assertEqual(failed["refunds"], 2)
        self.assertEqual(failed["sales_input"], 2)

    def test_bad_ids_and_duplicate_event(self):
        with (self.inputs / "events.csv").open("a") as f:
            print("HL-01,2026-06-01", file=f)
            print(" padded,2026-06-02", file=f)
        with (self.inputs / "sales.csv").open("a") as f:
            print("HL-01,ticketing,,sale,100,", file=f)
            print("HL-01,ticketing,R3,refund,1,T1 ", file=f)
        with (self.inputs / "loyalty.csv").open("a") as f:
            print("HL-01,B\t1,L1,10", file=f)
            print("HL-01,B2,L\x7f1,10", file=f)
        failed = self.assert_rejected("events", "sales_input", "loyalty_input")
        for check in ("events", "sales_input", "loyalty_input"):
            self.assertEqual(failed[check], 2)

    def test_missing_required_files(self):
        for name in ("events.csv", "sales.csv"):
            with self.subTest(name=name):
                path = self.inputs / name
                original = path.read_bytes()
                path.unlink()
                self.assert_rejected()
                path.write_bytes(original)

    def test_malformed_csv(self):
        for name, contents in [
            ("events", "event_date,event_id\n"),
            ("events", "event_id,event_date,extra\n"),
            ("sales", "junk\nevent_id,channel,txn_id,kind,cents,refund_of\n"),
            ("sales", "event_id,channel,txn_id,kind,cents,refund_of\nE,ticketing,T,sale,1\n"),
            ("loyalty", "event_id,activity_id,activity_id,points\n"),
            ("loyalty", ""),
        ]:
            with self.subTest(contents=contents):
                path = self.inputs / f"{name}.csv"
                original = path.read_bytes()
                path.write_text(contents)
                self.assert_rejected()
                path.write_bytes(original)

    def test_output_collision(self):
        events = self.inputs / "events.csv"
        alias = self.root / "alias.csv"
        alias.symlink_to(events)
        link = self.root / "link.csv"
        link.hardlink_to(events)
        loyalty = self.inputs / "loyalty.csv"
        loyalty.unlink()
        for path in (events, self.inputs / "sales.csv", loyalty, alias, link):
            with self.subTest(path=path):
                self.assert_rejected(args=("--output", path))
        self.assertFalse(loyalty.exists())

    def test_empty_calendar_preserves_report(self):
        # With no activity, only the calendar check can reject an empty batch.
        for name in ("sales.csv", "loyalty.csv"):
            source = self.inputs / name
            source.write_text(source.read_text().splitlines()[0] + "\n")
        path = self.root / "report.csv"
        run = self.run_reconcile("--output", path)
        self.assertEqual(run.returncode, 0, run.stderr.decode())
        good = path.read_bytes()
        self.assertIn(b"HL-01,2026-06-01,0,0,0,0,0,0", good)

        for contents in ("", "event_id,event_date\n"):
            with self.subTest(contents=contents):
                (self.inputs / "events.csv").write_text(contents)
                self.assert_rejected(args=("--output", path))
                self.assertEqual(path.read_bytes(), good)

    def test_atomic_export(self):
        path = self.root / "report.csv"
        path.write_bytes(b"old")
        with path.open("rb") as old:
            run = self.run_reconcile("--output", path)
            self.assertEqual(run.returncode, 0, run.stderr.decode())
            self.assertEqual(run.stdout, b"")
            self.assertEqual(old.read(), b"old")
        good = path.read_bytes()
        self.assertIn(b"HL-01,2026-06-01,12000", good)

        events = self.inputs / "events.csv"
        events.write_text(events.read_text().replace("06-01", "06-01junk"))
        self.assert_rejected("events", args=("--output", path))
        self.assertEqual(path.read_bytes(), good)
