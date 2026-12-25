# Tenant sales pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-sales-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)

A shopping mall company bills part of each store's rent as a share of its sales. A late or
wrong file holds up that billing. This app loads the files, holds bad
rows with a reason, and says which country is missing what.

**Live demo: [tenant-sales-pipeline-demo.tanglement.dev](https://tenant-sales-pipeline-demo.tanglement.dev)**

The malls, stores and figures are invented.

![Last night's sales files by country](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-sales-pipeline/docs/main.webp)

## Try it

1. Under **What happens tonight** choose **Peru's file does not arrive**, then press **Run tonight's pipeline**. Peru shows Late, an alert counts its 24 stores, and each Peru mall has 12 stores not billable.
2. Press **Load corrected files**. Peru turns Complete, and the load line reads 24 new and 48 unchanged.
3. Choose **Chile: resent, negative and inflated rows** and run it. The held rows table lists seven rows, each with a reason.
4. Choose **Peru renames the sales column** and run it. Peru shows Blocked, with the missing column named.
5. Choose **Chile's source times out once** and run it. The run table shows two attempts for the first task.

## What it does

The demo is one page.

| Part | What it does |
|---|---|
| What happens tonight | Picks one of six nights to run |
| Pipeline run | Shows each task with its state, attempts and result |
| Rows held by the data contract | Lists rows that failed a row check, with a reason. A blocked file shows on its country card |
| Mall sales and rent, month to date | Tonight's sales and visitors, rent ready to bill and stores not billable, per mall |
| Door counter stream | Counts visitor events, with duplicates dropped |

## Why it is built this way

- **The web app and the Spark job run the same SQL files.** DuckDB runs them here to keep the app small. The limit: the test comparing the two needs Java and was not run for this page.
- **A file with a missing column is held whole instead of guessed at.** Bad rows are held one by one. The limit: the column check reads the first row of each file, and the row checks are a short list.
- **A corrected row that passes the checks replaces the stored one for that store and date.** A second corrected load leaves the mall figures unchanged. The limit: a new run first drops tonight's rows.
- **Rent is ready when a store has as many rows as there are days so far in the month.** A partial month could under-bill. The limit: it counts rows, and does not check the dates or judge the figures.

![Rows held by the data contract](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-sales-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Country sales files] --> C[Contract check]
  C -->|accepted| M[Merge by store and date]
  C -->|held| Q[Held rows or blocked file]
  M --> G[Publish mall figures]
  D[Door counter events] --> G
  G --> A[FastAPI page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python and FastAPI |
| Transformations | SQL files for the row checks, merge and totals, run by DuckDB here and PySpark in the batch job |
| Schedule | An Airflow definition for the Spark job |
| Front end | One page of plain HTML with its own script |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
uvicorn tenantsales.app:app --port 8080
```

Then open port 8080 on your own machine. For the Spark tests also install the `spark` extra and Java.

## Technical details

- **Row checks:** unknown store, a different currency when one is given, negative or empty sales, a second report for a store and day, and sales over 5 times the store's usual day.
- **Jobs:** `spark_job.py` can write the sales table as Parquet split by date. `footfall_stream.py` is the Spark streaming form of the door counter feed.
- **Privacy:** there is no sign-in. State is shared by visitors, and a restart resets it.
- **Rent:** the larger of base rent for the days so far and a share of the month's sales.
- **Not included:** a cloud account, a business intelligence tool and a live scheduler. The Airflow file has not been run.
