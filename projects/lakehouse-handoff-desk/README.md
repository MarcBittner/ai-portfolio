# Lakehouse handoff desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lakehouse-handoff-desk.demo.tanglement.ai)

A tool for a consultant building a client's first trusted dataset. Raw files go through raw, cleaned
and reporting tables. A load that does not reconcile with the source's control totals is held, with the
line, customer or order behind each failed check. Every figure traces back to file lines, and the
handoff paper is written from the run.

**Live demo: [lakehouse-handoff-desk.demo.tanglement.ai](https://lakehouse-handoff-desk.demo.tanglement.ai)**

The client and all of its data are made up.

## What it does

- Bronze, silver and gold layers in SQL: type rules, quarantine, latest version by `ROW_NUMBER`, star schema.
- Gate: line count, rejected lines, order count, amount, repeated keys, rows lost or doubled in joins.
- Three cleaning rules a client has to agree to; an export that is cut off stays held under all of them.
- Trace from a report figure to `orders.csv` line numbers.
- Three roles, enforced by the server, with a masked column.
- Column lineage, the SQL as it ran, and a downloadable handoff paper with a runbook.

## What it is not

The SQL runs in SQLite. Nothing runs on Microsoft Fabric, Azure, Spark, KQL or Power BI: the PySpark,
KQL and DAX on the page are texts, not run. There is no sign-in: the role picker shows what each role
would be granted. No scheduling and no AI model.

## Run it

```
pip install -e '.[dev]'
pytest && ruff check .
PYTHONPATH=src uvicorn lakehouse.api:app --port 8080
```
