from contextlib import chdir
import json
from pathlib import Path
import shutil
import subprocess
import sys

import reconcile
from test_reconcile import CALENDAR, HEADERS, ROOT, ProjectTest, revenue_lines


class InputTest(ProjectTest):
    def assert_rejected(self, *checks, args=()):
        run = self.run_reconcile(*args)
        self.assertEqual(run.stdout, b"")
        if not checks:
            self.assertEqual(run.returncode, 2, run.stderr.decode())
            self.assertIn(b"error:", run.stderr)
            return
        self.assertEqual(run.returncode, 1, run.stderr.decode())
        results = json.loads((self.root / "target/run_results.json").read_text())
        failed = {r["unique_id"].split(".")[2]: r["failures"]
                  for r in results["results"] if r["status"] == "fail"}
        self.assertTrue(set(checks) <= failed.keys(), run.stderr.decode())
        return failed

    def test_input_required(self):
        run = subprocess.run([sys.executable, "reconcile.py"], cwd=self.root, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"--input-dir", run.stderr)

    def test_format_characters_in_identifiers(self):
        sale = revenue_lines()[0]
        self.write_lines([sale, dict(sale, txn_id=sale["txn_id"] + "\u200b")])
        self.assert_rejected()
        self.write_csv("sales")
        for name, fields in [
            ("events", ("event_id",)),
            ("sales", ("event_id", "txn_id", "refund_of")),
            ("loyalty", ("event_id", "activity_id", "member_id")),
        ]:
            for field in fields:
                with self.subTest(name=name, field=field):
                    row = ["a\u2060b" if k == field else "x" for k in HEADERS[name]]
                    self.write_csv(name, [row])
                    with self.assertRaisesRegex(ValueError, field):
                        reconcile.stage_inputs(self.inputs, self.root)
            self.write_csv(name, CALENDAR if name == "events" else [])

    def test_invalid_fields(self):
        name, date = CALENDAR[0]
        self.write_csv("events", [
            *CALENDAR[2:-1], CALENDAR[2], (" " + name, date), ("", date),
            (name, date[:-2] + "00"), (CALENDAR[1][0], ""), ("year-zero", "0000-01-01"),
        ])
        line = revenue_lines()[0]
        bad = [
            dict(event_id=CALENDAR[-1][0]), dict(txn_id=""), dict(txn_id=line["txn_id"] + "\t"),
            dict(kind="refund", refund_of=""), dict(kind="refund", refund_of=line["txn_id"] + " "),
            dict(refund_of=line["txn_id"]), dict(channel=""), dict(kind=""),
        ]
        cents = line["cents"]
        bad.extend(dict(cents=value) for value in
                   ("", "0", "-" + cents, "+" + cents, "0" + cents, cents + ".5", cents * 4))
        self.write_lines([line | change for change in bad])
        failed = self.assert_rejected("events", "sales_input")
        self.assertEqual(failed["events"], 6)
        self.assertEqual(failed["sales_input"], len(bad))

    def test_conflicting_key_and_refunds(self):
        # Corrupt copies only. No refunds are inferred from the source.
        food, merch, other, original, third, _, sale, conflict = revenue_lines()[:8]
        self.assertGreater(int(merch["cents"]), int(food["cents"]))
        self.assertLess(max(int(other["cents"]), int(third["cents"])), int(original["cents"]))
        self.write_lines([
            food, dict(merch, kind="refund", channel=food["channel"], refund_of=food["txn_id"]),
            original,
            dict(other, kind="refund", refund_of=original["txn_id"]),  # Wrong channel.
            dict(third, kind="refund", channel=original["channel"],
                 refund_of=original["txn_id"]),  # Wrong event.
            sale, dict(sale, cents=conflict["cents"]),
        ])
        failed = self.assert_rejected("sales_grain", "source_keys", "refunds")
        self.assertEqual(failed["sales_grain"], 1)
        self.assertEqual(failed["refunds"], 3)

    def test_cumulative_refund_limit(self):
        self.write_csv("events", [("001", "2025-02-01")])
        sales = [
            ("001", "ticketing", "a", "sale", 300, ""),
            ("001", "ticketing", "b", "refund", 50, "a"),
        ]
        path = self.root / "report.csv"
        self.write_csv("sales", [*sales, ("001", "ticketing", "c", "refund", 250, "a")])
        run = self.run_reconcile("--output", path)
        self.assertEqual(run.returncode, 0, run.stderr.decode())
        self.assertEqual(run.stdout, b"")
        previous = path.read_bytes()
        self.assertEqual(previous.splitlines()[1:], [b"001,2025-02-01,0,0,0,0,,"])

        self.write_csv("sales", [*sales, ("001", "ticketing", "c", "refund", 251, "a")])
        run = self.run_reconcile("--output", path)
        self.assertEqual(run.returncode, 1, run.stderr.decode())
        self.assertEqual(run.stdout, b"")
        self.assertIn(b"Failure in test refunds", run.stderr)
        self.assertNotIn(b"Traceback", run.stderr)
        self.assertNotIn(b"CalledProcessError", run.stderr)
        self.assertEqual(path.read_bytes(), previous)

    def test_missing_required_files(self):
        for name in ("events.csv", "sales.csv"):
            with self.subTest(name=name):
                path = self.inputs / name
                original = path.read_bytes()
                path.unlink()
                self.assert_rejected()
                path.write_bytes(original)

    def test_malformed_csv(self):
        events, sales, loyalty = (HEADERS[k] for k in ("events", "sales", "loyalty"))
        line = revenue_lines()[0]
        for name, header, rows in [
            ("events", events[::-1], []),
            ("events", events + events[:1], []),
            ("events", events, [CALENDAR[0][:1]]),
            ("sales", events, [sales]),
            ("sales", sales, [[line[key] for key in sales[:-1]]]),
            ("loyalty", loyalty[:2] + loyalty[1:2] + loyalty[3:], []),
            ("loyalty", [], []),
        ]:
            with self.subTest(name=name, header=header):
                path = self.inputs / f"{name}.csv"
                original = path.read_bytes() if path.exists() else None
                self.write_csv(name, rows, header)
                with self.assertRaisesRegex(ValueError, name + ".csv"):
                    reconcile.stage_inputs(self.inputs, self.root)
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)

    def test_invalid_output_path_stops_before_build(self):
        for path in (self.inputs, self.root / "missing" / "report.csv"):
            with self.subTest(path=path):
                self.assert_rejected(args=("--output", path))
                self.assertFalse((self.root / "arena.duckdb").exists())

    def test_output_collision(self):
        self.assert_rejected(args=("--output", self.inputs / "loyalty.csv"))
        with chdir(self.root):
            def reject(path):
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "--output"):
                    reconcile.check_output(self.inputs, path)

            reconcile.check_output(self.inputs, None)
            reconcile.check_output(self.inputs, Path("report.csv"))
            Path("reports-backup").mkdir()
            reconcile.check_output(self.inputs, Path("reports-backup/report.csv"))
            for name in HEADERS:
                reject(self.inputs / f"{name}.csv")
            self.assertFalse((self.inputs / "loyalty.csv").exists())
            files = [self.inputs / "events.csv", self.inputs / "sales.csv"]
            for db in ("arena.duckdb", "spokane.duckdb"):
                for path in (Path(db), Path(db + ".wal")):
                    reject(path)
                    path.touch()
                    files.append(path)

            for source in ("data/spokane/concerts.csv", "reports/annual.csv", "templates/events.csv"):
                tree = Path(source).parts[0]
                nested = Path(tree) / "sub" / "nested"
                nested.mkdir(parents=True)
                files.append(Path(shutil.copy(ROOT / source, nested)))
                alias = Path(tree + "-alias")
                alias.symlink_to(nested)
                reject(Path(tree))
                reject(nested / "new.csv")
                reject(alias / ".." / "new.csv")
                (nested / "out.csv").symlink_to(self.root / "report.csv")
                reject(alias / "out.csv")

            for index, path in enumerate(files):
                alias = Path(f"alias-{index}")
                alias.symlink_to(path)
                link = Path(f"link-{index}")
                link.hardlink_to(path)
                for output in (path, alias, link):
                    reject(output)

    def test_atomic_export(self):
        self.write_csv("loyalty")
        path = self.root / "report.csv"
        previous = (ROOT / "reports/concert_ranking.csv").read_bytes()
        path.write_bytes(previous)
        with path.open("rb") as old:
            run = self.run_reconcile("--output", path.name)
            self.assertEqual(run.returncode, 0, run.stderr.decode())
            self.assertEqual(run.stdout, b"")
            self.assertEqual(old.read(), previous)
        good = path.read_bytes()
        self.assert_report(good, with_lines=False, loyalty=("0", "0"))

        events = self.inputs / "events.csv"
        for contents in ("", ",".join(HEADERS["events"]) + "\n"):
            with self.subTest(contents=contents):
                events.write_text(contents)
                self.assert_rejected(args=("--output", path))
                self.assertEqual(path.read_bytes(), good)

        name, date = CALENDAR[0]
        self.write_csv("events", [(name, date + "junk"), *CALENDAR[1:]])
        self.assert_rejected("events", args=("--output", path))
        self.assertEqual(path.read_bytes(), good)
