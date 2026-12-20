# Build a local event report

From the project root, activate a Python 3.11 virtual environment and run

    python -m pip install -r requirements.txt
    python reconcile.py --input-dir "/path/to/venue exports"
    python reconcile.py --input-dir "/path/to/venue exports" --output report.csv

Each invocation rebuilds six tables in `arena.duckdb` and runs nine dbt tests.
The first command after installation prints UTF-8 CSV to stdout. dbt logs go
to stderr. Use `--output` to replace a file atomically after validation. Its
parent directory must exist. Shell redirection can truncate a file before the
build starts. The runner reserves the three input paths even when loyalty is absent.
Keep private output outside the repository. The runner rejects destinations in
`data/`, `reports/` and `templates/`, as well as its database files.

## CSV contract

Use UTF-8 (optional BOM), commas, double quotes and the exact first row shown
for each file. Double embedded quotes. Every row must have the header's field
count. `events.csv` must include at least one event. An empty or header-only
calendar fails before the build and leaves any existing report intact.
A header alone is valid for `sales.csv` and `loyalty.csv` and means zero records.

| Filename | Header |
| --- | --- |
| `events.csv` | `event_id,event_date` |
| `sales.csv` | `event_id,channel,txn_id,kind,cents,refund_of` |
| `loyalty.csv` (optional) | `event_id,activity_id,member_id,points` |

IDs are case-sensitive text. Leading zeroes, punctuation and internal spaces
are significant. Empty IDs, leading or trailing whitespace and control characters
are invalid. IDs and refund references cannot contain Unicode format characters
(category `Cf`), including zero-width spaces. Reference events by their exact ID in both activity files.

- Supply one calendar row per event with a valid `YYYY-MM-DD` date (years 0001–9999). Events
  can share a date and can have no activity.
- Use `ticketing`, `concessions` or `merchandise` as the channel. A `sale`
  leaves `refund_of` empty (keep the final comma). A `refund` has its own
  transaction ID and references a sale in the same event and channel.
  Total refunds cannot exceed that sale. Both kinds use positive USD cents.
- Loyalty points are positive for earning and negative for redemption.
  Cents and points must fit signed 64-bit integers. Use decimal digits
  without zero padding, a plus sign, fractions or zero values.
- Exact repeated sales and loyalty rows count once. Conflicting rows with
  the same `(event_id, channel, txn_id)` or `(event_id, activity_id)` fail.
  Equal amounts on different transactions count separately.

## Reading the report

Each event gets one row ordered by text ID. Channel and net totals subtract
refunds. Missing sales contribute zero. Members count distinct member IDs per
event and points sum signed activity. Without `loyalty.csv`, both measures
are unknown (SQL NULL, empty CSV fields). With the file present, an event
without activity gets zero for both. Import IDs as text in spreadsheets to
preserve leading zeroes and avoid interpreting punctuation as formulas.

## Limits and storage

Use one writer and a stable batch. Keep source files outside the checkout.
The runner streams validated CSVs into a temporary project directory, then
passes the paths and schemas to dbt. Allow disk space for this copy and the
database. The final report is buffered in memory. Keep the database, logs,
dbt artifacts and reports local. Use a separate checkout for unrelated
datasets. A failed build can leave partial tables. Rerun the script after
changes. `dbt test --profiles-dir .` checks the last tables without reloading.

Azure is opt-in. Install `azure.txt` with pip and append
`--upload ACCOUNT CONTAINER` only to send the summary to an existing container
using [DefaultAzureCredential](https://learn.microsoft.com/azure/storage/blobs/storage-blob-upload-python). A local save happens first. The upload refuses
to overwrite `gold/event_summary.csv`. An upload failure leaves the save intact.

Run `python -m unittest -v` from the root. The tests run dbt in temporary
projects. The amount checks use the [published concert table](../data/spokane/README.md).
They convert concessions and merchandise dollars to cents, using the concert
name and source column to identify each line. These are event-level amounts.
The tests cannot establish how many purchases or loyalty members were present.

For the optional loopback Azurite check, use Node.js 24 and npm. This test sends
two different public report files to the same local blob and verifies that
the second upload fails without changing the original. It does not read your
transaction database or require an Azure account.

```sh
python -m pip install -r azure.txt
npm install --no-save --no-package-lock --ignore-scripts --no-audit --no-fund azurite@3.35.0
python check_azurite.py
```
