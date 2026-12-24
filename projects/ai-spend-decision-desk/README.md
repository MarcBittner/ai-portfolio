# AI Spend Decision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-spend-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A leadership team has more AI and data ideas than money, and two of them have already been
announced. This desk says which to fund, which to pause until the data is safe to use, and which
to stop. It also checks whether work already funded is used and pays back.

**Live demo: [ai-spend-decision-desk-demo.tanglement.dev](https://ai-spend-decision-desk-demo.tanglement.dev)**

The insurer, the initiatives and the figures are invented.

![The decisions table, with an announced project on pause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-spend-decision-desk/docs/main.webp)

## Try it

1. Read the table under **Decisions**. **Member chat assistant** was announced, and is marked **Pause** although its three year value is positive.
2. Press **Member chat assistant**. **For the finance conversation** shows cost and benefit by year. **For the platform team conversation** shows which controls are too weak and what each fix costs.
3. Set **First year budget** to 3000 and **Benefit confidence** to 55, then press **Run the numbers**. The assistant moves to **Stop**. The data platform stays funded, because other work depends on it.
4. Press **Delivery check**. One platform is marked **Stop and redesign**, because few people use it.
5. Press **Steering memo** to read the recommendation for these inputs, then **Copy memo**.

## Screens

| Screen | What it does |
|---|---|
| Decisions | Fund, Pause, Later or Stop for eight initiatives, with the reason and the detail behind it |
| Roadmap | Funded work by quarter, dependencies first, two teams at once |
| Delivery check | Use, benefit and spend against plan for three running projects |
| Steering memo | A memo filled in from the same figures |

## Why it is built this way

- **Four controls can pause work that pays back.** Lineage, privacy, model risk and a named owner each have to meet the readiness bar. The limits: data quality and governance are scored too, but do not pause work. At bar 3, with the other inputs as they start, the data platform is funded with data quality below the bar. The bar is an input, and at 1 the member chat assistant is no longer paused.
- **The rules are dbt models.** The decisions are SQL views that a data team can read and test. The page only shows them. The limit: the roadmap order and the memo text are written in Python.
- **Shared foundations are judged with the work that needs them.** At 55 percent confidence the data platform loses money alone, and is still funded. The limit: that work counts even when the budget does not reach it. At a budget of 900 the platform is funded and the work that needs it is not.
- **Money is handed out in a fixed order.** Foundations come first, then the highest return per dollar. The limit: once an initiative no longer fits, those after it wait too, even if a smaller one would fit.
- **One visitor's inputs do not reach another.** Each request changes the scenario inside a transaction, reads the views and rolls back. The limit: requests take turns behind one lock.

![One initiative, with its yearly figures and the controls below the bar](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-spend-decision-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> E[Engine: scenario, roadmap, memo]
  E --> D[(DuckDB file with dbt views)]
  C[CSV seeds] --> T[dbt build] --> D
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | DuckDB, with dbt seeds, views and data tests |
| Page | One HTML file with its script inside |
| Tests | pytest on a freshly built warehouse, dbt data tests, ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-spend-decision-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd dbt && python -m dbt.cli.main build --profiles-dir . && cd ..
pytest
uvicorn desk.main:app   # http://localhost:8000
```

## Technical details

- **Value:** present value over three years at a 10 percent discount rate. Year one carries the build cost, the fixes and half the benefit.
- **Delivery rules:** under 40 percent of planned weekly users means stop and redesign. Under 80 percent of planned benefit, or over 115 percent of planned spend, means intervene.
- **Inputs:** budget from 0 to 20000 thousand dollars, confidence from 10 to 100 percent. The server refuses other values.
- **API:** the routes are listed at `/docs`.
- **Tests:** they cover the paused project, the budget, dependencies, the shared platform, the roadmap, the delivery verdicts and that inputs do not persist.
- **Limits:** no sign-in, no saved scenarios and no loading of your own data. The app calls no language model, although it is about AI spending.
