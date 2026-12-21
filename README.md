# Venue data warehouse

[![Warehouse](https://github.com/agammann/venue-data-warehouse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/agammann/venue-data-warehouse/actions/workflows/ci.yml)

Explore five years of Spokane Arena attendance and revenue, or [reconcile your own ticketing, concessions and merchandise exports](#reconcile-your-own-transactions). The public reports use figures from the [Spokane Public Facilities District](https://www.spokanepfd.org/documents/2015yer.pdf#page=25). The transaction workflow runs separately on files you provide.

**[Explore the arena figures](https://project-demos.alx21.chatgpt.site/venue-data-warehouse/)** · [Demo source](https://github.com/agammann/venue-data-warehouse/blob/main/docs/try-it.html)

## Read the reports

Open a CSV on GitHub to browse or download it. No installation or account is required.

| Report | What it answers |
| --- | --- |
| [Revenue by event type](reports/annual.csv) | Which categories gained or lost revenue and attendance from 2011 to 2015? |
| [Concert revenue per admission](reports/concert_ranking.csv) | Which of the 16 concerts in 2015 earned the most for the venue relative to crowd size? |
| [Reconciliation](reports/reconciliation.csv) | Where do the rows disagree with the published totals, and by how much? |

**Concert revenue rose by $509,459 in 2015.** The arena reported $3,747,562 across all categories, up $588,355 from 2014. The largest changes were in concerts, family shows and sports.

| Event type | 2014 revenue | 2015 revenue | Change | 2015 attendance | Revenue per admission |
| --- | ---: | ---: | ---: | ---: | ---: |
| Concerts | $593,101 | $1,102,560 | +$509,459 | 125,127 | $8.81 |
| Family Shows | $465,368 | $819,574 | +$354,206 | 115,084 | $7.12 |
| Sports | $586,665 | $271,750 | −$314,915 | 54,653 | $4.97 |

The district lists hockey and football separately from Sports. Dollar amounts are historical venue revenue before the separate admission tax. They include rental income.

Luke Bryan’s concert led in total venue revenue ($105,232 for 10,898 admissions). Volbeat led in **revenue per admission** ($16.79), with $46,197 in venue revenue and 2,751 admissions.

The 16 [concert rows](data/spokane/concerts.csv) add to $1,102,562, which is $2 above the published subtotal. The warehouse preserves both figures. The [source notes](data/spokane/README.md) link each input to the original tables and explain the discrepancies.

## Rebuild the public reports

[Download the repository](https://github.com/agammann/venue-data-warehouse/archive/refs/heads/main.zip) or clone it. In the project root, use Python 3.11 in an active virtual environment. The public workflow only needs DuckDB.

```sh
python -m pip install duckdb==1.4.3
python warehouse.py
python warehouse.py --check
python -m unittest -v test_warehouse
```

The [runner](warehouse.py) reads the bundled [source tables](data/spokane), executes the [SQL queries](queries) and writes `spokane.duckdb` and the three [CSV reports](reports). Run `--check` on a clean checkout to detect missing or stale reports without rewriting them.

Open `spokane.duckdb` in DuckDB to query the saved `annual`, `concert_ranking` and `reconciliation` views. For example, this query finds the three categories with the largest year-over-year revenue changes in 2015.

```sql
SELECT event_type, revenue_usd, yoy_revenue_usd, usd_per_admission
FROM annual
WHERE year = 2015
ORDER BY abs(yoy_revenue_usd) DESC
LIMIT 3;
```

## Reconcile your own transactions

Keep your files in a folder outside the repository. In that folder, fill in the [events](templates/events.csv) and [sales](templates/sales.csv) CSVs. Add [loyalty](templates/loyalty.csv) only if you have that data. See the [column definitions and validation rules](docs/inputs.md) before exporting from your ticketing or point-of-sale system. This workflow expects **integer US cents**. It never treats the Spokane figures as transactions.

```sh
python -m pip install -r requirements.txt
python reconcile.py --input-dir ../exports --output ../event_summary.csv
```

The [dbt models](models) produce one row per event, including events with no sales. You get net revenue by channel, the event total, distinct loyalty members and net points. Without the loyalty file the last two fields are blank. Use `--output` to preserve the previous CSV if a check fails. Without it the CSV goes to standard output and diagnostics go to standard error.

- A repeated transaction counts once. Two purchases with the same amount and different IDs both count.
- [Refund checks](tests/refunds.sql) require an original sale in the same event and channel. Cumulative refunds cannot exceed that sale.
- The [reconciliation test](tests/reconcile.sql) recomputes totals directly from the inputs. It catches differences even if a join multiplied otherwise valid rows.

The transaction database, logs and exports can contain private information. Keep them local. The public reports never need them.

## Run the tests

Run the full suite on Linux or macOS, or in WSL on Windows. The file replacement tests use symbolic links and replace an open file. Install the core dependencies in `requirements.txt` and run the following command from the repository root.

```sh
python -m unittest -v
```

The public tests check the district figures. The dbt tests use temporary copies of [published concert revenue lines](data/spokane/concerts.csv) to check arithmetic. They also test duplicate inputs, invalid refund references and missing loyalty data. No customer records are included. The [GitHub workflow](.github/workflows/ci.yml) also checks the optional Azure export against a local emulator. For the upload settings and limitations, see [storage and export](docs/inputs.md#limits-and-storage).
