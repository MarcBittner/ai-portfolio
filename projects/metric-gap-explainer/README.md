# Metric gap explainer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://metric-gap-explainer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

Four reports show the same metric, and each says something else. For the team that owns the shared
tables, this desk reads their SQL, shows what each difference is worth in points, helps settle one definition, and
writes it as a dbt project.

**Live demo: [metric-gap-explainer-demo.tanglement.dev](https://metric-gap-explainer-demo.tanglement.dev)**

All health plans, members, purchases and reports are invented.

![Four reports with four numbers, and the gap between two of them split into three differences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/metric-gap-explainer/docs/screenshot.png)

## Try it

1. Look at **Why two of them differ**. The scorecard says 41.95% and the engagement dashboard 59.00%. Three differences explain all of it. The largest, +13.87, comes from leaving out members who bought nothing.
2. Under **Settle the definition**, answer the two open questions with **By member only** and **No, only settled purchases**. The desk stops you: 236 rows are counted twice.
3. Choose **By the coverage row valid on day 1 of the month**. The metric is now 40.1%. One health plan falls below the use its contract guarantees, and three plans need a notice. Read the drafts and tick **Notice is ready** for each.
4. Press **Build the dbt project**, then **Download the project**.
5. Press **Check this report**. The sample query redefines the metric in two places. Change it, or paste your own.

## What it does

| Part | What it does |
|---|---|
| Reports | Runs each report's SQL and marks joins that count rows twice |
| Why two of them differ | Splits the gap between any two reports into named differences, with the SQL of both sides |
| Settle the definition | Lists the questions the reports answer differently, with the result of each answer |
| Can the definition go live? | Four checks, the effect on each health plan, and a draft notice where one is needed |
| The dbt project | Gold models, tests, a semantic layer metric and the list of reports that use it |
| Check another report | Compares a pasted query with the settled definition |

## Why it is built this way

- **The shares add up.** Differences affect each other, so changing them one by one gives a different answer in each order. The desk runs every mixture of the two queries and averages over all orders.
- **It compares meaning, not text.** DuckDB parses each query. Names, order and layout are made equal first, so `BETWEEN` and two comparisons count as the same filter. A pasted query is also run as written, and refused if the parsed version gives other numbers. Two queries can still mean the same in ways it does not see. It then says that the number is the same but the SQL differs.
- **Double counting is measured on the data.** The desk counts the rows before and after each join. A definition that repeats summed rows cannot be built.
- **Customers are part of the change.** A plan whose number moves by 1 point or more, or falls below its guarantee, needs a notice first.
- **The project is run by dbt itself.** A test in this folder builds the generated project with dbt and compares every plan's number. A second test shows that dbt stops the version that counts members twice.

![A settled definition with its four checks, and what each health plan will see](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/metric-gap-explainer/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  R[Report SQL] --> P[Parse and make equal]
  P --> D[Find the differences]
  D --> M[Run every mixture]
  S[(Silver tables in DuckDB)] --> M
  M --> B[Share of each difference]
  B --> Q[Answers to the questions]
  Q --> G{Four checks}
  G -->|pass| T[dbt project]
  G -->|fail| Q
```

## Stack

| Part | Built with |
|---|---|
| Service | Python 3.11, FastAPI |
| SQL parser and data | DuckDB, in memory |
| Generated project | dbt models, tests, semantic model and exposures |
| Page | HTML, CSS and JavaScript, no build step |

## Run it

```bash
docker build -t metric-gap-explainer .
docker run --rm -p 8080:8080 metric-gap-explainer
```

Then open http://localhost:8080. For the tests:

```bash
pip install -e ".[dev]"
pytest -q
```

The same comparison works on two files, and ends with exit code 1 if they differ, so a build can stop on it:

```bash
python -m metricgap src/metricgap/reports/check_sample.sql src/metricgap/reports/scorecard.sql
```

## Technical details

- The server keeps no answers and no pasted query. Your answers stay in your browser.
- Pasted queries can read only the four sample tables. They reach no files and no network. One query may run for 4 seconds and one comparison for 12.
- A query must return `plan_id` and one number. Window functions, `UNION` and reading one table twice in a `SELECT` are refused with a reason. Two queries may differ in at most 8 places.
- The project comes with a DuckDB profile. It also holds a Databricks metric view. Neither the models nor the view have been run on Databricks, because this demo has none.
- If purchases count by posting day, the project leaves out the test that a member spends no more than the month's allowance. A purchase of late February can post in March.
- [docs/claims.md](docs/claims.md) lists what each claim here rests on.
