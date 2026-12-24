# Can the old data warehouse be switched off in time?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://warehouse-switch-off-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A company that moves to a new data platform pays for the old one until its last table is out of use.
This planner reads the old warehouse's own SQL and query log and works out which tables are really needed.
It gives the switch-off date, the cost, the order of the work and the questions to ask before anything is left behind.

**Live demo: [warehouse-switch-off-planner-demo.tanglement.dev](https://warehouse-switch-off-planner-demo.tanglement.dev)**

The company, its tables, its SQL and its log are invented.

![The plan: 34 of 46 tables move, three days before the license renews](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-switch-off-planner/docs/screenshot.png)

## Try it

1. Open the page. Moving 34 of 46 tables switches the old warehouse off 3 days before the license renews. Moving everything would miss that date and cost one more license.
2. Press **Trust only 3 months of log**. The date looks better, but four tables that finance reads once a year would be lost. Press **Trust the whole log again**.
3. Press **Web team: keep the funnel**. The table comes back with the two big ones that fill it, and the plan is one day late.
4. Press **Add a third engineer**. The plan is in time again.
5. Open **Owners** and press **Draft** in a row to write the question to that table's owner. Then open **Scope** for the sheet the delivery team gets.

## Screens

| Screen | What it does |
|---|---|
| Plan | The switch-off date against the license, and a map of the tables with the reason for each decision |
| Order | Which report or app moves when, and which could be stopped instead |
| Owners | Who still has to agree, and a drafted question for each table |
| Scope | Work, cost, hand rewrites and assumptions, as text or CSV |
| Files | The table list, SQL and query log, to replace with your own |

## How the AI is kept honest

- **Code decides what moves, not a model.** It follows each query in the log back through views and jobs to the first table. The page shows that path. It reads T-SQL only.
- **A nightly load or a row count is not use.** Only lines marked as readers count, so a monitor that touches each table does not keep it alive. A wrong mark is not noticed.
- **What the log cannot show becomes a question.** Some SQL is put together as it runs, and its tables cannot be seen. The planner names those readers instead of guessing.
- **A model may write one or two sentences, and code writes the facts.** The model describes what a table holds. Code refuses names and numbers that are not in the SQL, and words about whether the table is needed. It cannot tell a wrong description made of right names.
- **It works without a model.** If none is connected, or its sentence is refused, a rule lists the column names, which tells less, and the screen says so.

![Finance tables that a three-month log would lose](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-switch-off-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, files kept in the browser] -->|files and terms| A[FastAPI]
  A --> F[File checks]
  F --> S[SQL scanner: reads, writes, hard parts]
  S --> G[Needed tables and jobs]
  G --> P[Days, order, date and cost]
  G --> Q[Question to an owner]
  Q <-->|optional| M[Chat model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Pydantic |
| SQL reading | A small T-SQL scanner written for this app |
| Model | A chat completions endpoint through httpx, optional |
| Tests | pytest and Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t warehouse-switch-off-planner .
docker run -p 8080:8080 warehouse-switch-off-planner
```

Tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Effort:** half a day for a table plus a day for each terabyte, one day for a job, two for a reader. SQL that has to be rewritten, such as a cursor, adds days. These are planning figures, shown under **Cost and testing**, not measurements.
- **Date:** working days are shared equally between the engineers, then both warehouses run side by side for the weeks you set. Off on the day of the renewal counts as too late. Holidays are not known.
- **Order:** with up to 12 readers the planner finds the best of all orders. It picks the one in which shared tables are filled twice for the shortest time.
- **SQL:** the scanner follows the keywords that introduce a table. It covers T-SQL only and does not check that a statement is valid.
- **Privacy:** the files live in the visitor's browser and are sent with each request. The server keeps no copy. A connected model gets the SQL of the one table it describes.
- **Settings:** `LLM_GATEWAY_URL` connects a model. `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Limits:** 2,000 tables, 1,000 jobs and views, 10,000 log lines and 12 engineers. The server works out one plan at a time.
- **Not included:** sign-in, a connection to a live warehouse, and running the converted SQL.
