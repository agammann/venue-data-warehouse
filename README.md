# Venue data warehouse for Harbor Lights Arena

[![Warehouse](https://github.com/agammann/venue-data-warehouse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/agammann/venue-data-warehouse/actions/workflows/ci.yml)

**Should two concession purchases of $9.50 count twice?** At event HL-02 they should. They have different transaction IDs. A 5,000-cent refund arrived twice with the same ID and counts only once.

This dbt project reconciles ticketing, concessions, merchandise and loyalty activity for two fictional shows. The data is synthetic. DuckDB runs locally. You can build the report and run every test without an Azure account.

## Build the report

Use Python 3.11 with `venv` and Bash on Linux, macOS or Windows with WSL. On Windows, run the commands in your WSL terminal.

If you prefer a [ZIP download](https://github.com/agammann/venue-data-warehouse/archive/refs/heads/main.zip), extract it and open a terminal in the folder containing this README. To get the same files with Git, run the following commands.

```sh
git clone https://github.com/agammann/venue-data-warehouse.git
cd venue-data-warehouse
```

Create an isolated environment and build the report from the repository root.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

[The runner](demo.py) builds six tables and runs ten SQL tests. Expect `PASS=16` in the dbt logs and two event rows in the CSV. Logs go to standard error.

## Check the result

Sales are net USD cents. Members are distinct loyalty participants per event. Points are earned minus redeemed.

Event | Date | Ticketing | Concessions | Merchandise | Net | Members | Points
---|---|---:|---:|---:|---:|---:|---:
HL-01 | 2026-06-01 | 12000 | 1750 | 2400 | 16150 | 2 | 120
HL-02 | 2026-06-02 | 9000 | 1900 | 0 | 10900 | 1 | 90

Together the shows net **$270.50**. At HL-02 the refund brings net ticket sales to 9,000 cents. Two separate 950-cent purchases add 1,900 cents. There were no merchandise sales.

## Save or refresh the report

To save a local CSV, run this command from the project root.

```bash
python demo.py --output report.csv
```

The command stages a new file and replaces the destination only after the build and checks succeed. If validation fails, the previous report stays intact. The destination directory must already exist. Avoid redirecting output with `>` here because the shell can empty the existing file before Python starts.

After editing a source CSV, **rerun the build**. The command `dbt test --profiles-dir .` checks the existing tables in `arena.duckdb`. It does not reload the CSVs. A failed build can leave partial tables, so fix the input and rebuild before querying them.

## How the warehouse prevents double counting

| Layer | What happens | Check |
| --- | --- | --- |
| [Bronze](models/bronze) | Read [sales](data/sales.csv), [loyalty activity](data/loyalty.csv) and the [calendar](data/events.csv) as text. | Reject malformed amounts and unknown events before reporting. |
| [Silver](models/silver) | Drop exact repeats. Identify a sale by event, channel and transaction ID, and a loyalty activity by event and activity ID. | [Validate refunds](tests/refunds.sql) against the original sale. Reject conflicting IDs and excessive cumulative refunds. |
| [Gold](models/gold/event_summary.sql) | Aggregate sales and loyalty separately before joining to the calendar. Each event gets one row, even with a missing channel. | [Recalculate totals](tests/reconcile.sql) directly from the source rows and compare in both directions. |

At HL-01, ticket T1 contributes 8,000 cents once. Subtract a 2,000-cent refund and add 6,000 cents for T2. The 12,000-cent ticket total stays the same regardless of how many times a member earns points.

This is a full rebuild for two shows. It assumes one writer and refunds in the same event and channel as the sale. Intentional changes to the example totals require updating [the expected rows](tests/fixture.sql) and [the CSV assertion](test_demo.py).

## Test the failure cases

After a successful build, keep the virtual environment active. Run `python -m unittest -v` for the core checks. With just the core dependencies, five tests pass and the Azure client test is skipped. To run all six, install the optional SDKs. No sign-in is needed.

```bash
python -m pip install -r azure.txt
python -m unittest -v
```

The [input tests](test_inputs.py) run in temporary directories. They verify that a malformed header, invalid date or unexpected third event stops the export. They also check that a rejected batch leaves an existing report intact. [The export test](test_demo.py) checks the CSV bytes and Azure client settings. Expect the test suite to end with `OK`.

### Optional storage emulator

With Node.js 24 and npm available in the same shell, run the [Azurite](https://learn.microsoft.com/azure/storage/common/storage-use-azurite) integration test.

```bash
npm install --no-save --no-package-lock --ignore-scripts --no-audit --no-fund azurite@3.35.0
python check_azurite.py
```

[The check](check_azurite.py) starts a temporary local emulator, uploads the report and reads it back. It then tries to replace the blob with different data. Expect `PASS: exact bytes, 409 BlobAlreadyExists, original intact`. The conflict is intentional. The check does not validate live Azure permissions.

### Optional live export

Run `python demo.py --upload ACCOUNT CONTAINER` **only if you intend to write to an existing Azure container**. Replace the two arguments with the account and container names. Use a private container and a [DefaultAzureCredential identity with write access](https://learn.microsoft.com/azure/storage/blobs/storage-blob-upload-python). The command sends only `gold/event_summary.csv` and fails if that blob already exists. If you also specify `--output`, the local save happens first. An upload error does not undo that save.

## Related examples

The [settlement pipeline](https://github.com/agammann/venue-airflow-pipeline) shows how to roll back a bad load. The [customer matching example](https://github.com/agammann/venue-identity-resolution) handles shared and conflicting contact details. Each example has its own synthetic inputs.
