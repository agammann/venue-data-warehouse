import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

ROOT = Path(__file__).resolve().parent
REPORTS = {
    "annual": "year, event_type",
    "concert_ranking": "revenue_rank, event_date, event_name",
    "reconciliation": "year, source",
}
# Spokane PFD 2015, pp. 39 and 44. Pin the transcription independent of row order.
DIGESTS = {
    "history": "45083eb7b066c0aaf97737f29bf33664bb06835d1f0a5f913a076f542821ea46",
    "totals": "420fc64e85137915b47d98c9fba3bcd406737bffb79a57b3ae7f80c150e14c3d",
    "concerts": "cd4fcdbab8716ee2f59b9f1a3bfa3a7a876f6e16d3e235d8cdfad2633c1f10cb",
}


def load(db, path):
    table = path.stem
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader, [])
        rows = list(reader)
    width = 1 if table == "totals" else 2
    keys = set()
    for i, row in enumerate(rows, 2):
        key = tuple(row[:width])
        if len(row) != len(header) or len(key) != width or key in keys or not all(key):
            raise ValueError(f"{path}:{i}: malformed row or duplicate key {key}")
        keys.add(key)
        for j, value in enumerate(row[width:], width):
            if table == "concerts" and 3 <= j < len(header) - 1 and not value:
                continue
            if not value.isascii() or not value.isdecimal() or (j == width and int(value) == 0):
                raise ValueError(f"{path}:{i}: invalid {header[j]}")
    canonical = json.dumps([header, *sorted(rows)])
    if hashlib.sha256(canonical.encode()).hexdigest() != DIGESTS[table]:
        raise ValueError(f"{path}: schema, coverage or values differ from published data")

    types = {"event_date": "DATE", "event_name": "VARCHAR", "event_type": "VARCHAR"}
    columns = ", ".join(f"{c} {types.get(c, 'BIGINT')}" for c in header)
    db.execute(f"CREATE TABLE {table} ({columns})")
    marks = ", ".join("?" for _ in header)
    db.executemany(f"INSERT INTO {table} VALUES ({marks})",
                   [[v or None for v in row] for row in rows])


def build(root=ROOT, check=False):
    reports = root / "reports"
    with TemporaryDirectory(dir=None if check else root) as tmp:
        stage = Path(tmp)
        database = stage / "spokane.duckdb"
        with duckdb.connect(str(database)) as db:
            for table in DIGESTS:
                load(db, root / "data" / "spokane" / f"{table}.csv")
            for name, order in REPORTS.items():
                sql = (ROOT / "queries" / f"{name}.sql").read_text(encoding="utf-8")
                db.execute(f"CREATE VIEW {name} AS {sql}")
                db.execute(
                    f"COPY (SELECT * FROM {name} ORDER BY {order}) TO ? (FORMAT CSV, HEADER)",
                    [str(stage / f"{name}.csv")],
                )

        files = sorted(stage.glob("*.csv"))
        if check:
            stale = [f.name for f in files if not (reports / f.name).is_file()
                     or f.read_bytes() != (reports / f.name).read_bytes()]
            if stale:
                raise ValueError("Missing or stale reports: " + ", ".join(stale))
            return
        reports.mkdir(exist_ok=True)
        database.replace(root / database.name)
        for f in files:
            f.replace(reports / f.name)


def main():
    parser = argparse.ArgumentParser(
        description="Build spokane.duckdb and reports/*.csv from data/spokane beside this script.")
    parser.add_argument("--check", action="store_true",
                        help="Compare reports in temporary storage. Exit 1 on missing or stale CSVs without updating files.")
    args = parser.parse_args()
    try:
        build(check=args.check)
    except (ValueError, OSError, csv.Error, duckdb.Error) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
