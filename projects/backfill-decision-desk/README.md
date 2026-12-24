# Backfill Decision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://backfill-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Wrong data loaded for days and no alarm went off. The data platform lead must decide what to rebuild, for which dates, at what cost, and who has to be told. This app works that out from the project's own SQL. It then rehearses the repair and shows what each plan would leave broken.

**Live demo: [backfill-decision-desk-demo.tanglement.dev](https://backfill-decision-desk-demo.tanglement.dev)**

All clinics, patients, payers and numbers are invented.

![The advice for a bad load: size, cost, end time and reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backfill-decision-desk/docs/screenshot.png)

## Try it

1. Read the blue box. Heart monitors sent wear time in days instead of hours for 13 days. The advice: 8 tables on a Medium warehouse for 58.6 credits.
2. Press **Rehearse all three**. Rerunning only the bad days leaves 746 wrong and 312 doubled rows. A full refresh loses 25,407 rows of history. This plan leaves 0 in each column.
3. Set **Most credits you will sign off** to `50` and press Enter. The advice moves to Small and names the two products that will be late.
4. Under **If you wait**, press **Use this start** on Saturday. 30 and 31 Oct are gone from landing before the repair reads them. The blue box says so and names the products that stay wrong.
5. Press **Reset sample data**. Under **If a job dies half way**, press **Stop it half way**, then **Resume from this job**.

## What it does

| Part | What it does |
|---|---|
| Advice | One recommendation in the blue box, with reasons |
| What each way of repairing it leaves behind | Runs two common habits and this plan, and counts wrong, doubled, lost and changed rows |
| What runs, in this order | Jobs by earliest deadline, around the nightly load. Select a table to see why, read its SQL or change it |
| Who to tell | Each product with its deadline and a message for its owner |
| If you pay more | Five warehouse sizes |
| If you wait | Later start days |
| If a job dies half way | Stops a job after its delete, shows what may still go out, and resumes |
| Open your dbt project | Plans on your own `manifest.json`, with optional `run_results.json` |

## Why it is built this way

- **Dates come from the SQL, not from a guess.** A 28-day average stays wrong for 27 days after the last bad day. Limit: without a date column it can follow, the whole table is replaced or left to a person.
- **How a table loads decides how it is repaired.** Rerunning an append adds rows twice, and a merge leaves rows that should not exist. So days are deleted and written again in one transaction. Limit: a job cut by the nightly load runs as several transactions.
- **Sent rows stay as they were sent.** A dated correction table goes next to them. Limit: somebody has to mark the table as sent.
- **It names what a rerun will not fix.** Examples are days that landing has deleted, and snapshots. Limit: it trusts the retention you type in or the project states.
- **The plan is checked, not trusted.** The rehearsal runs the runbook's own SQL and compares each table with a clean build. Limit: this works on the sample landing tables only.

![What three repair plans leave behind when the repair starts too late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backfill-decision-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: project and inputs] -->|/api/plan| P[plan.py: what, which days, advice]
  P --> R[reading.py: column lineage]
  R --> J[DuckDB SQL parser]
  P --> S[schedule.py: deadlines and nightly load]
  B -->|/api/rehearse, /api/drill| X[sandbox.py: rehearsal]
  X --> P
  X --> D[(DuckDB in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Planner and API | Python 3.11, FastAPI, Pydantic |
| SQL parsing and rehearsal | DuckDB, in memory |
| Screen | React 18, TypeScript, Vite |
| Sample project | dbt, 13 models, compiled with dbt-duckdb |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
python -m ruff check src tests
pytest -q
python -m uvicorn backfill.main:app --port 8080
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** your project stays in the browser tab until you close it. Only models, sources and exposures are sent. The server keeps no project.
- **Your own SQL:** the rehearsal has no file or network access, 96 MB of memory and a 20 second limit. One runs at a time.
- **Rehearsal data:** 60 invented monitor returns a day. A project on other landing tables gets the plan and the runbook, but no rehearsal.
- **Credits:** hours of jobs times the hourly rate of the size. Run times come from the project or `run_results.json`. The sample's minutes are invented.
- **Limits:** up to 1,500 models. SQL is read with DuckDB's grammar. What it does not understand counts as fully bad.
- **Tests:** date windows, schedules and advice were worked out by hand first. Others rehearse several faults, a half-dead job and hostile SQL.
- **Not included:** running anything on your warehouse, sign-in, and sending the messages.
