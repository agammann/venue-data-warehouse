import argparse
import csv
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from tempfile import TemporaryDirectory

import duckdb


HEADERS = {
    "events": ["event_id", "event_date"],
    "sales": ["event_id", "channel", "txn_id", "kind", "cents", "refund_of"],
    "loyalty": ["event_id", "activity_id", "member_id", "points"],
}


def check_output(input_dir, output):
    import os

    if output is None:
        return

    if not output.parent.is_dir() or output.is_dir():
        raise ValueError("--output must name a file in an existing directory")

    # Check both the entry replaced by rename and the target of any final link.
    destination = output.resolve()
    paths = {Path(os.path.abspath(output)), output.parent.resolve() / output.name, destination}
    exists = output.exists()
    protected = [input_dir / f"{name}.csv" for name in HEADERS]
    for root in {Path.cwd(), Path(__file__).resolve().parent}:
        for db in ("arena.duckdb", "spokane.duckdb"):
            protected.extend([root / db, root / (db + ".wal")])
        for name in ("data", "reports", "templates"):
            tree = root / name
            for base in (tree, tree.resolve()):
                if any(path.is_relative_to(base) for path in paths):
                    raise ValueError(f"--output is reserved under {tree}")
            if exists:
                for path in tree.rglob("*"):
                    if path.is_file() and output.samefile(path):
                        raise ValueError(f"--output would overwrite {path}")

    for path in protected:
        if path.resolve() in paths or (exists and path.exists() and output.samefile(path)):
            raise ValueError(f"--output would overwrite {path}")


def stage_inputs(input_dir, folder):
    """Check the CSV structure and give DuckDB literal, glob-free paths."""
    has_loyalty = True
    for name, header in HEADERS.items():
        path = input_dir / f"{name}.csv"
        with (folder / path.name).open("w", encoding="utf-8", newline="") as staged:
            writer = csv.writer(staged)
            writer.writerow(header)
            if name == "loyalty" and not path.exists() and not path.is_symlink():
                has_loyalty = False
                continue
            if not path.is_file():
                raise ValueError(f"Expected a CSV file at {path}")
            with path.open(encoding="utf-8-sig", newline="") as source:
                reader = csv.reader(source, strict=True)
                if next(reader, None) != header:
                    raise ValueError(f"{path} must start with {','.join(header)}")
                has_rows = False
                for row in reader:
                    if len(row) != len(header):
                        raise ValueError(f"{path} line {reader.line_num} needs {len(header)} fields")
                    for field, value in zip(header, row):
                        if field.endswith("_id") or field == "refund_of":
                            if any(unicodedata.category(c) == "Cf" for c in value):
                                raise ValueError(f"{path} line {reader.line_num} invalid {field}")
                    writer.writerow(row)
                    has_rows = True
                if name == "events" and not has_rows:
                    raise ValueError(f"{path} must contain at least one event")
    return has_loyalty


def report():
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    with duckdb.connect("arena.duckdb", read_only=True) as db:
        rows = db.execute("""
            select event_id, event_date, ticketing_cents, concessions_cents,
                   merchandise_cents, net_cents, members, points
            from event_summary order by event_id
        """)
        writer.writerow(col[0] for col in rows.description)
        writer.writerows(rows.fetchall())
    return out.getvalue().encode("utf-8")


def upload(account, container, payload):
    from azure.identity import DefaultAzureCredential
    from azure.storage.blob import BlobClient

    if not re.fullmatch("[a-z0-9]{3,24}", account):
        raise ValueError("Invalid Azure storage account")
    if not re.fullmatch("[a-z0-9](?:[a-z0-9]|-(?!-)){1,61}[a-z0-9]", container):
        raise ValueError("Invalid container")
    with DefaultAzureCredential() as identity, BlobClient(
        account_url=f"https://{account}.blob.core.windows.net",
        container_name=container,
        blob_name="gold/event_summary.csv",
        credential=identity,
    ) as blob:
        blob.upload_blob(payload, overwrite=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--input-dir", type=Path, required=True, metavar="PATH",
                        help="Directory with events.csv, sales.csv and optional loyalty.csv")
    parser.add_argument("--upload", nargs=2, metavar=("ACCOUNT", "CONTAINER"))
    parser.add_argument("--output", type=Path, metavar="PATH",
                        help="Atomically replace PATH after checks instead of writing to stdout")
    args = parser.parse_args()
    with TemporaryDirectory(dir=".", prefix=".venue-inputs-") as folder:
        try:
            check_output(args.input_dir, args.output)
            has_loyalty = stage_inputs(args.input_dir, Path(folder))
        except (OSError, ValueError, csv.Error) as exc:
            parser.error(str(exc))
        variables = {"input_dir": Path(folder).name, "headers": HEADERS,
                     "has_loyalty": has_loyalty}
        try:
            subprocess.run(
                ["dbt", "build", "--profiles-dir", ".", "--no-version-check",
                 "--vars", json.dumps(variables)],
                check=True, stdout=sys.stderr,
            )
        except subprocess.CalledProcessError as exc:
            raise SystemExit(exc.returncode) from None
    payload = report()
    if args.output:
        with TemporaryDirectory(dir=args.output.parent) as folder:
            staged = Path(folder) / "report.csv"
            staged.write_bytes(payload)
            staged.replace(args.output)
    else:
        sys.stdout.buffer.write(payload)
    if args.upload:
        upload(*args.upload, payload)


if __name__ == "__main__":
    main()
