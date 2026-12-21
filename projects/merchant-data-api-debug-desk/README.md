# merchant-data-api-debug-desk

A Django REST API serves card-transaction data to a data science team and to outside developers. Three things decide whether it holds up as the product grows: paging that stays fast on a table that keeps getting bigger, finding a production slowdown from what the database actually did, and handing a day of data to analysts without loading it all into memory. This page shows each one on 120,000 made-up transactions across 40 merchants.

**Live:** https://merchant-data-api-debug-desk-demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **Keep it fast as the data grows.** Press "Compare paging" with the default 60,000 rows skipped. Offset paging walks past every skipped row; the cursor query starts at the last row seen, and its plan shows the range condition (`ts>?`). Press "Walk three cursor pages" to see the API's own cursor, with the query count and time it reports in response headers.
2. **Deploy A, "the list got slow".** Run as shipped: 51 queries for one request, because each row loads its merchant separately. The desk says so from the query count and points to the fix. Apply the fix: one query.
3. **Deploy B, "the merchant total got slow".** Run as shipped: the plan reads the whole table because a migration dropped the index. Apply the fix: the plan becomes an index search and the answer is unchanged.
4. **Hand a day to the data team.** Stream the export for a day. The page checks the number of settled rows in the file against a SQL summary of the same day.

## Why it is built this way

- Offset paging gets slower with every page and can skip or repeat rows when data arrives mid-walk. A cursor on (time, id) does neither, so the API uses it.
- A slowdown is diagnosed from evidence the database gives for free: statements sent and the query plan. The findings come from those two things, not from a guess about the endpoint.
- The export streams in chunks, so a day with millions of rows costs the same memory as a day with a hundred.

## Run it locally

```bash
cd projects/merchant-data-api-debug-desk
pip install -e ".[dev]"
PYTHONPATH=src DJANGO_SETTINGS_MODULE=desk.settings python -m django runserver 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.12, Django 5 (ORM, `select_related`, `QuerySet.iterator`, streaming responses), gunicorn, SQLite file rebuilt on start with a seeded generator. Container with `GET /health`, `$PORT`.
- **API:** `GET /api/v1/transactions?merchant=&limit=&cursor=` and `GET /api/v1/export/daily?day=`, key in `X-Api-Key`; responses carry `X-Query-Count` and `X-Query-Ms`.
- **Keyset query:** `(ts, id) > (?, ?) order by ts, id` on a composite index `(merchant_id, ts)`; the id is the table's row id, so the index also gives the sort order.
- **Findings** (`diagnose.py`): 10 or more statements for one request is an N+1; a plan that scans the table for a merchant filter is a missing index.
- **Not covered:** the data is SQLite, not a production Postgres; the plans differ in wording, not in what they teach.
