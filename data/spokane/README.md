# Spokane Arena source notes

The Spokane Public Facilities District published these figures for Spokane Veterans Memorial Arena in its [2015 Year End Report](https://www.spokanepfd.org/documents/2015yer.pdf). This snapshot is historical. Running the warehouse requires no connection to the publisher.

| Input | What one row represents | Where to verify it |
| --- | --- | --- |
| [history.csv](history.csv) | One event category in one calendar year | [Printed page 44, PDF page 25](https://www.spokanepfd.org/documents/2015yer.pdf#page=25), attendance and revenue tables |
| [totals.csv](totals.csv) | The district's published total for one calendar year | [Printed page 44](https://www.spokanepfd.org/documents/2015yer.pdf#page=25), final row of each table |
| [concerts.csv](concerts.csv) | One entry in the district's 2015 Concerts section | [Printed page 39, PDF page 22](https://www.spokanepfd.org/documents/2015yer.pdf#page=22), all 16 rows above the subtotal |

## How the figures were transcribed

The annual tables use years as columns. The CSVs pair the attendance and revenue cells for each year and category. They retain the district's category names from page 44, including `Other`. The district labels that 2015 category `Meetings` on [page 42](https://www.spokanepfd.org/documents/2015yer.pdf#page=24). Hockey and football have their own rows, so `Sports` covers a separate category.

Concert dates use the report year and ISO format. Names follow the event table, including abbreviations. Amounts omit currency symbols and thousands separators. The nine revenue columns follow the printed order from rental through other revenue. A blank stands for a printed dash. It contributes zero to the component sum but stays blank in the source. The reported total is transcribed independently.

All amounts are **nominal whole US dollars**. Attendance counts admissions and can include repeat visitors. Revenue per admission divides reported event revenue by attendance. The numerator includes venue rental, so the ratio cannot measure an individual fan's spending. The district's per-capita table on page 45 adds admission tax. The calculations here exclude that separate tax. For the difference between gross merchandise sales and the share due to the arena, see [page 47](https://www.spokanepfd.org/documents/2015yer.pdf#page=26).

## How to reconcile the reports

Every difference below uses **sum of detail minus published figure**. Keep the published values for comparisons. Adding concert rows to the annual categories would count that activity twice.

- Attendance ties in every year and across all 16 concerts.
- The annual category sums differ from the published revenue totals by $0, −$1, +$1, +$1 and $0 from 2011 through 2015.
- In 2015, the concert totals sum to $1,102,562. The district's concert subtotal is $1,102,560 on both pages 39 and 44.
- Nine concerts have a difference between the sum of the nine revenue columns and the event total. For example, Neil Young's components add to $63,146 against $63,148 reported.

The source presents whole dollars. It does not establish why these differences occurred. No balancing entries have been added. To audit a figure, compare the input row with the linked page, then rebuild the reports using the [project instructions](../../README.md).

## Reproducing the snapshot

The [loader](../../warehouse.py) checks each input against a SHA-256 hash of its header and sorted rows. This detects accidental edits while allowing line-ending and row-order changes. The hashes identify this transcription. Verification against the original report still requires comparing the source tables above. Use the [transaction workflow](../../README.md#reconcile-your-own-transactions) for your own data.
