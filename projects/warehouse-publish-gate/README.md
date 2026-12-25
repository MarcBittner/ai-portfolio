# Creator campaign data with a publish gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://warehouse-publish-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)

A company that runs creator campaigns keeps orders in one database and reports from a separate
warehouse. A bad row or a renamed column can give a brand wrong revenue. This app moves the
changes across, tests them, and keeps the last good numbers on screen when a test fails.

**Live demo: [warehouse-publish-gate.demo.tanglement.ai](https://warehouse-publish-gate.demo.tanglement.ai)**

All data is invented. The demo is one shared copy, so another visitor's clicks show up too.

![Source to warehouse screen with ingestion status and campaign numbers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-publish-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Run an hour of activity**. The posts and orders tables turn late.
2. Press **Sync changes**, then **Build and publish**. The banner reads "Version 2: all 15 tests passed on the last build."
3. Press **Add bad orders**, **Sync changes**, **Build and publish**. The banner reads "Publish blocked: 3 of 15 tests failed" and two bad rows are listed. Press **Quarantine failing rows**, then **Build and publish** to publish version 3.
4. Press **Rename a source column**, **Run an hour of activity**, **Sync changes**. The orders table is held with the reason, while posts still loads. Press **Map the new column**, then **Sync changes**, and orders catches up.
5. Under "Who may read it", choose AI agent and raw.orders, then press **Run query**: it is denied. Choose creator_performance and run again: email and payout are masked.

## What it does

| Part | What it does |
|---|---|
| Buttons and log | Run activity, sync, build, break something, fix it |
| Ingestion and freshness | Row counts, waiting changes, lag against a target and a status per table |
| Campaign performance | Published numbers, failed tests, sample rows for column tests, quarantined rows |
| Who may read it | A query as AI agent, analyst or finance, with denial or masking, and lineage |
| Managed connector or our own? | Managed or own connector cost per table, from prices and volumes you type |

## Why it is built this way

- **The published tables change when the tests pass.** Models build to the side, and one transaction copies them over. The gate covers the published tables, not the raw ones, which the finance role can read straight after a sync.
- **A renamed column holds its own table.** The connector compares each changed row's column names with the expected list. It does not check value types, and it notices nothing until a row changes. Delivering the last batch again drops the held label until the next sync.
- **A batch delivered twice is skipped by log position.** Each row remembers the last change applied to it. The limit: replaying right after quarantine can put quarantined orders back.
- **The app runs the dbt models and column tests with a small runner of its own.** A test runs a real dbt build. It compares campaign numbers on clean data and the count of failed column tests on bad data.

![Blocked publish with the failing rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-publish-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[SQLite source and change log] --> C[Connector]
  C --> R[DuckDB raw]
  R --> B[Build schema]
  B --> T{Tests pass?}
  T -->|yes| P[Published tables]
  T -->|no| K[Keep last version]
  P --> Q[Role queries]
  R -->|finance, raw orders| Q
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Warehouse | DuckDB, with SQLite as the source database |
| Models | A dbt project in `dbt/` |
| Page | One HTML file with no build step |
| Tests | pytest, including a comparison with dbt |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/warehouse-publish-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pubgate.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **How it fits together:** SQLite stands in for the operational Postgres database, and triggers log row changes. The rename step itself is not logged, so it shows up at the next change. `connector.py` checks column names and merges into `raw`. `models.py` builds the models and runs the tests in `schema.yml` plus a revenue reconciliation. `platform.py` publishes, tracks freshness and applies the read policy.
- **Freshness:** the clock is simulated. An hour of activity moves it 60 minutes.
- **Quarantine:** one press moves up to 5 rows per failing order test.
- **Data:** state lives in memory, is shared by visitors, and resets when the server restarts.
- **Privacy:** the role picker shows the policy. It is not sign-in.
- **Not included:** a real AWS, BigQuery or Fivetran connection, or a scheduler. DuckDB stands in for the warehouse, so the SQL is not checked against BigQuery. Lineage is per model, not per column.
- **Costs:** the default prices are placeholders, not vendor quotes.
