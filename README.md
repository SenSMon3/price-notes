# Price Notes

Price Notes tracks prices by item and date in SQLite. Import CSV or JSON files, set price alerts and open the chart as a local HTML file.

![A two-month price history for four sample items](docs/report.png)

## Generate a sample report

Use Python 3.11 or later. The sample runs in memory and leaves your database alone.

~~~sh
python -m pip install -r requirements.txt
python prices.py --sample
~~~

Open `prices.html`. Click an item to isolate its curve and click it again to bring the others back. You can zoom to the last 7 or 30 days and overlay a seven-day moving average.

Of the 243 rows in the [sample CSV](examples/quotes.csv), two are invalid and one repeats a quote. The chart uses the remaining 240 records.

## Import a file

Save this as `april.csv` in UTF-8. A JSON array of objects with the same three fields also works.

~~~csv
date,item,price
2026-04-28,Desk lamp,119.00
2026-04-29,Desk lamp,115.72
~~~

~~~sh
python prices.py april.csv --below "Desk lamp=120"
~~~

This import flags the latest lamp price, 115.72. Supply `--below` on each run to check the latest quote against an inclusive threshold. Run `python prices.py` again without a file to rebuild the report from `quotes.sqlite`. To keep a second history, pass `--db other.sqlite --out other.html`.

For each item and date, the last valid quote wins. Gaps stay blank. The moving average uses the observations available within seven calendar days. The HTML contains the full price history.

## Compare exports

~~~sh
python ledger.py examples/quotes.csv
python ledger.py examples/revised.csv --against examples/previous.csv
python periods.py examples/quotes.csv --unit month
~~~

In the [sample comparison](examples/changes.json), March 2 has two quotes. The second wins at 144.3. March 5 appears as removed because its only price in the new export is blank.

The checker expects `YYYY-MM-DD` and positive prices with up to 15 integer digits and 6 decimal places. It reports the last physical line of each CSV record or the one-based position in a JSON array.

The [monthly report](examples/monthly.json) stops on April 29. Use `--unit week` for Monday through Sunday, or `--start` and `--end` to narrow the range. By default, `jumps` flags values more than four median absolute deviations from the previous seven days' median. It needs at least four observations. When the deviation is zero, any change stands out.

Install pytest and run `python -m pytest -q` for the test suite.
