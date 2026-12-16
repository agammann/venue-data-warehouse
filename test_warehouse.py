import csv
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

import warehouse


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "data" / "spokane"
        shutil.copytree(warehouse.ROOT / "data" / "spokane", self.data)
        self.reports = self.root / "reports"
        self.db = self.root / "spokane.duckdb"

    def rows(self, name):
        with (self.reports / f"{name}.csv").open(newline="") as f:
            return list(csv.DictReader(f))

    def test_published_numbers(self):
        warehouse.build(self.root)
        annual = self.rows("annual")
        self.assertEqual(len(annual), 35)
        self.assertTrue(all(not r["yoy_attendance"] and not r["yoy_revenue_usd"]
                            for r in annual[:7]))
        by_year_type = {(r["year"], r["event_type"]): r for r in annual}
        self.assertEqual(by_year_type["2015", "Concerts"], {
            "year": "2015",
            "event_type": "Concerts",
            "attendance": "125127",
            "revenue_usd": "1102560",
            "usd_per_admission": "8.81",
            "yoy_attendance": "44086",
            "yoy_revenue_usd": "509459",
            "revenue_share_pct": "29.42",
        })
        concerts = self.rows("concert_ranking")
        self.assertEqual(len(concerts), 16)
        self.assertEqual(concerts[0]["event_name"], "Volbeat")
        self.assertEqual(concerts[0]["usd_per_admission"], "16.79")
        self.assertEqual([int(r["variance_usd"]) for r in concerts],
                         [0, 0, -2, 1, 1, 0, -1, 1, 0, -1, 1, 0, 0, 0, 1, 1])
        with duckdb.connect(str(self.db), read_only=True) as db:
            self.assertIsNone(db.execute(
                "SELECT alcohol_usd FROM concerts WHERE event_name = 'Winter Jam'"
            ).fetchone()[0])
        self.assertEqual([(int(r["attendance_delta"]), int(r["delta_usd"]))
                          for r in self.rows("reconciliation")],
                         [(0, 0), (0, -1), (0, 1), (0, 1), (0, 0), (0, 2)])

    def test_saved_views_without_sources(self):
        warehouse.build(self.root)
        self.data.rename(self.root / "offline")
        with duckdb.connect(str(self.db), read_only=True,
                            config={"enable_external_access": False}) as db:
            views = db.execute(
                "SELECT table_name FROM information_schema.views WHERE table_schema = 'main'"
            ).fetchall()
            self.assertTrue({"annual", "concert_ranking", "reconciliation"}
                            <= {name for (name,) in views})
            self.assertEqual(db.execute(
                "SELECT attendance, yoy_revenue_usd FROM annual "
                "WHERE year = 2015 AND event_type = 'Concerts'"
            ).fetchall(), [(125127, 509459)])
            self.assertEqual(db.execute(
                "SELECT event_name FROM concert_ranking WHERE revenue_rank = 1"
            ).fetchall(), [("Volbeat",)])
            self.assertEqual(db.execute(
                "SELECT attendance_delta, delta_usd FROM reconciliation "
                "WHERE year = 2015 AND source = 'concerts'"
            ).fetchall(), [(0, 2)])

    def test_check(self):
        warehouse.build(self.root)
        self.db.unlink()
        warehouse.build(self.root, check=True)
        self.assertFalse(self.db.exists())
        stale = self.reports / "annual.csv"
        missing = self.reports / "concert_ranking.csv"
        stale.write_text("old")
        missing.unlink()
        with self.assertRaisesRegex(ValueError, "annual.csv.*concert_ranking.csv"):
            warehouse.build(self.root, check=True)
        self.assertEqual(stale.read_text(), "old")
        self.assertFalse(missing.exists())

    def test_bad_data_preserves_build(self):
        warehouse.build(self.root)
        before = {p: p.read_bytes() for p in [self.db, *self.reports.iterdir()]}
        path = self.data / "concerts.csv"
        good = path.read_text()
        for bad in (good + good.splitlines()[1], good.split("2015-11-27")[0],
                    good.replace("11524", "0"), good.replace("14729", "1.5"),
                    good.replace("83066", "83067")):
            with self.subTest(row=bad.splitlines()[1]):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    warehouse.build(self.root)
                for p, content in before.items():
                    self.assertEqual(p.read_bytes(), content)


if __name__ == "__main__":
    unittest.main()
