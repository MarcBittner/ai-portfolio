# Portfolio load gate

A solar and battery portfolio moves to a new asset manager. The previous servicer sends four CSV files (sites, contracts, meter readings, invoices) and a control sheet. This tool loads them, checks them and publishes the result only when every problem has a decision. All data is made up.

Live demo: https://portfolio-load-gate.demo.tanglement.ai

## What it does

- One contract per feed (columns, types, key, known renames) in `src/loadgate/feeds.py`; the same code loads every feed.
- A renamed column holds the whole file until the mapping is applied.
- Checks: types, exact and conflicting duplicates, unknown site or contract, output above what the site can make, missing month, amount against rate, billed kWh against the meter.
- Reconciliation: received rows equal loaded plus held plus duplicates, and both are compared with the sender's control sheet.
- Decisions carry a name and a reason. The exception report downloads as CSV.
- Curated tables are built with SQL (`src/loadgate/sql/`): two dimensions, one fact table per site and month, and a view each for finance, operations and asset management.
- Any site-month traces back to its file lines.

## Limits

The SQL runs on in-memory SQLite, not on Snowflake or PostgreSQL. The steps run in order inside one request, not under Airflow. The role switch shows the views and is not access control. Nothing is stored: the browser sends its decisions with each request.

## Run

```
pip install -e ".[dev]"
pytest
uvicorn loadgate.api:app --app-dir src --port 8080
```
