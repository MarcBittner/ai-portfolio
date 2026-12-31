# Unreported Trade Desk

A tax agency has its registry of taxpayers and three outside files: county licences, marketplace shops and
delivery-app merchants. No file shares an ID with another. This tool joins the records that are the same business,
raises the ones that sell without a matched registration or far above what they reported, and cites the source rows.

**Live demo: https://unreported-trade-desk.demo.tanglement.ai**

All data is made up.

## Try it

1. Open a finding: why it was raised, what the data supports, what it cannot support, and the source rows.
2. Under **Matches**, say whether an unsure pair is one business. The cases are worked out again.
3. Under **Sources**, add a marketplace row of your own. Rows that cannot be read are rejected with a reason.
4. Under **Rules & SQL**, move the thresholds.

## How it works

Python and SQL (SQLite, in memory per request). `pipeline.py` normalises names, addresses and phones, uses SQL to
pick candidate pairs, scores them, joins them with union-find (a person's "not the same" also holds through a third
record), and totals each business in SQL. Fixed rules, no AI model.

## Run

```
pip install -e ".[dev]"
uvicorn tradedesk.api:app --app-dir src
pytest
```
