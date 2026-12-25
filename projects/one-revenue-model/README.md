# One revenue model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://one-revenue-model.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A consumer brand sells online, through a marketplace and in retail stores. Its board deck,
retail report and marketing dashboard each work out revenue their own way, so the numbers
disagree. This demo puts one tested model beside the three old jobs and explains the gap.

**Live demo: [one-revenue-model.demo.tanglement.ai](https://one-revenue-model.demo.tanglement.ai)**

All sales data is invented.

![Three reports showing what each says today, the shared model's figure and the reasons they differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-revenue-model/docs/main.webp)

## Try it

1. Press **Reset data**. Each report on **Board, retail, marketing** shows its old figure, the shared model's figure and why they differ. **Unexplained** reads $0.00.
2. Under **Board deck**, open **Old job SQL**, then press **Move report to shared model**. The old figure is marked as retired.
3. Open **Pipeline incidents** and press **ERP sends last week's invoices twice**. The banner reads **Publish blocked** and the last good figure stays published.
4. Press **Investigate** to see the cause, the effect on the month and the fix. Press **Apply fix and rebuild**, and version 2 is published.
5. Open **Warehouse cost** and press **Estimate cost**. It compares rebuilding each table in full with re-reading the newest days.

## What it does

| Part | What it does |
|---|---|
| Board, retail, marketing | Old figure, shared figure, listed reasons they differ, the unexplained rest and the old SQL, by month |
| Pipeline incidents | Three kinds of bad load, the failed test, the first failing rows and an investigation |
| Warehouse cost | Monthly scan cost of a full rebuild against an incremental one |

## Why it is built this way

- **Net revenue has one definition.** One dbt model, `fct_revenue`, holds it. Retail counts what retailers are invoiced less their deductions, not the shelf price shoppers paid.
- **A report moves when its difference adds up.** The server refuses while a test fails or part of the difference is unexplained. The limit: it checks the month you have chosen, and the move applies to all months.
- **Tests run before publishing.** A failed test leaves the last good shared tables in place. The old jobs do not read these shared tables.
- **No language model investigates.** Fixed queries give the cause, so the same fault gives the same answer. The limit: they are written for the three faults the page can inject, and are told which one you pressed.

![A blocked publish with the failed test, the failing rows and the cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-revenue-model/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  A --> W[warehouse.py: load, build, publish gate]
  W --> R[dbtlite.py runs the dbt files]
  W --> D[(DuckDB in memory)]
  W --> P[reports.py: old SQL and reasons]
  A --> C[cost.py: estimate]
  P --> D
  R --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | DuckDB in memory, standing in for a cloud warehouse |
| Model | A dbt project: staging and mart models, column tests and custom SQL tests |
| Page | One HTML file with its own inline script |
| Tests | pytest, with dbt-duckdb to compare the app's runner with real dbt |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/one-revenue-model
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn onerevenue.app:app --port 8080
```

Then open port 8080.

## Technical details

- **Runner:** the app runs the dbt model files and custom SQL tests with a small runner of its own, which rewrites the column tests in Python. A test runs real dbt on the same data and compares the two.
- **Data:** six months of orders, invoices, refunds, shelf sales and ad spend, built from a fixed seed.
- **Incidents:** the incident figures use the latest month. One incident can be open at a time.
- **Limits:** cost figures are estimates, from the inputs on screen and fixed assumptions such as 220 bytes a row.
- **Privacy:** there is no sign-in. Data and report moves are shared by visitors until a reset or restart.
- **API:** described at `/docs`.
- **Not included:** real connectors, scheduling, accounts.
