import argparse
import csv
import io
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb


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
    parser.add_argument("--upload", nargs=2, metavar=("ACCOUNT", "CONTAINER"))
    parser.add_argument("--output", type=Path, metavar="PATH",
                        help="Atomically replace PATH after checks instead of writing to stdout")
    args = parser.parse_args()
    subprocess.run(
        ["dbt", "build", "--profiles-dir", ".", "--no-version-check"],
        check=True, stdout=sys.stderr,
    )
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
