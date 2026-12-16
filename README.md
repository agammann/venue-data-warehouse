# Harbor Lights Arena · Venue data warehouse

[![Warehouse](https://github.com/agammann/venue-data-warehouse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/agammann/venue-data-warehouse/actions/workflows/ci.yml)

**Should two identical $9.50 concession purchases count twice?** At event HL-02 they should. The purchases have different transaction IDs. A $50 refund, however, arrived twice with the same ID and must count once. This small dbt project shows how those decisions affect a venue’s nightly revenue.

The included data is synthetic. The warehouse runs in DuckDB, with an optional Azure Blob Storage export. No cloud account is needed to run the example or tests.

## Build the report

Use Python 3.11 on Linux, macOS or Windows with WSL. Run commands from the project root after cloning or extracting the ZIP.

```bash
git clone https://github.com/agammann/venue-data-warehouse.git
cd venue-data-warehouse
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

[The runner](demo.py) builds six tables and runs ten dbt tests before writing CSV to standard output. Save the report with `python demo.py > report.csv`. Build logs go to standard error. A failed check stops the export. Inspect the last build in `arena.duckdb` or run `dbt test --profiles-dir .` to retest it.

## Expected results

All money is net USD cents. Members are distinct loyalty participants per
event. Points are earned minus redeemed.

Event | Date | Ticketing | Concessions | Merchandise | Net | Members | Points
---|---|---:|---:|---:|---:|---:|---:
HL-01 | 2026-06-01 | 12000 | 1750 | 2400 | 16150 | 2 | 120
HL-02 | 2026-06-02 | 9000 | 1900 | 0 | 10900 | 1 | 90

Together the two shows net **$270.50**. At HL-02, tickets total $90 after the refund. The two concessions add $19. No merchandise was sold.

## Why the counts hold up

| Layer | What happens | Check |
| --- | --- | --- |
| [Bronze](models/bronze) | Read [sales](data/sales.csv), [loyalty activity](data/loyalty.csv) and the [calendar](data/events.csv) as text. | Reject malformed amounts and unknown events before reporting. |
| [Silver](models/silver) | Drop exact repeats. Identify a sale by event, channel and transaction ID, and a loyalty activity by event and activity ID. | [Validate refunds](tests/refunds.sql) against the original sale. Reject conflicting IDs and excessive cumulative refunds. |
| [Gold](models/gold/event_summary.sql) | Aggregate sales and loyalty separately before joining to the calendar. Each event gets one row, even with a missing channel. | [Recalculate totals](tests/reconcile.sql) directly from the source rows and compare in both directions. |

For a concrete check, follow ticket T1 at HL-01. Its repeated 8,000-cent sale contributes 8,000 cents once. Subtract the 2,000-cent refund and add ticket T2 at 6,000 cents. The resulting 12,000 cents stays the same regardless of how many times a member earns points.

## Test a bad batch and a duplicate export

After building the report, install the optional Python dependencies and run the tests. The [bad batch test](test_inputs.py) changes a temporary copy of the data. It expects four named checks to fail and no CSV output. The [export test](test_demo.py) checks the exact CSV and Azure client settings.

```bash
python -m pip install -r azure.txt
python -m unittest -v
```

To exercise the Azure SDK over HTTP with [Azurite](https://learn.microsoft.com/azure/storage/common/storage-use-azurite), install Node.js 24 and run the same commands as CI.

```bash
npm install --no-save --no-package-lock --ignore-scripts --no-audit --no-fund azurite@3.35.0
python check_azurite.py
```

[The integration check](check_azurite.py) starts an in-memory emulator on loopback, uploads the report, compares the downloaded bytes, then attempts to replace it with different data. Expect `409 BlobAlreadyExists` and the original bytes on the second read. This checks the storage behavior locally. It does not validate Azure permissions.

## Optional live export and limits

Only run `python demo.py --upload ACCOUNT CONTAINER` if you intend to write to an existing Azure container. Use a private container and a [DefaultAzureCredential identity with write access](https://learn.microsoft.com/azure/storage/blobs/storage-blob-upload-python). Only the aggregate `gold/event_summary.csv` is sent. An existing blob is never replaced.

This is a full rebuild for two shows. It assumes one writer and same-event refunds. A failed build can leave partial tables, so fix the input and rebuild before querying them. When intentionally changing fixtures, update [the expected rows](tests/fixture.sql) and the CSV assertion in [test_demo.py](test_demo.py).

## Related examples

The [settlement pipeline](https://github.com/agammann/venue-airflow-pipeline) shows how to roll back a bad load. The [customer matching example](https://github.com/agammann/venue-identity-resolution) handles shared and conflicting contact details. Each example has its own synthetic inputs.
