# Warehouse morning run desk: what broke overnight, and how to get it back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://warehouse-morning-run-desk.demo.tanglement.ai)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-4479A1)

Run a nightly pipeline with a fault in it, read the alert, recover the broken branch, check row-level
security and grants, and test a model change before it reaches production.

**Live demo: [warehouse-morning-run-desk.demo.tanglement.ai](https://warehouse-morning-run-desk.demo.tanglement.ai)**

All data is invented.

## Try it

Press **Guided tour**, or pick a fault in step 1.

## What it does

| Part | What it does |
|---|---|
| Run | Three connector loads, three staging models, a margin table, a report refresh; retries and held tasks |
| Checks | Freshness, volume, unique, not null, accepted values, join completeness |
| Recovery | Five fixes; only the one that meets the cause works. Incident note with owners, as Markdown |
| Access | Row filter by region, masked margin, grant review for people and service accounts |
| Release | A change built in dev and compared with production: rows, keys, revenue, report columns |

## What is real

The SQL and the checks run on every request, in an in-memory SQLite database. SQLite stands in for a cloud
warehouse, a small scheduler in `pipeline.py` stands in for Airflow, and the loads are functions that write
made-up rows in place of connectors. Freshness reads a load time the demo sets. Row filtering and grants are
applied by this program, not by a warehouse's own policies. Nothing is stored.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/warehouse-morning-run-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn morningrun.app:app --port 8080
```
