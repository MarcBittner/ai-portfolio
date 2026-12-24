# Backfill Decision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://backfill-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-2.0-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Wrong data loaded for days and no alarm went off. The data platform lead must now decide what to rebuild, for which dates, at what cost, and who has to be told. This app works that out from the project's own SQL, then rehearses the repair and shows what each plan would leave broken.

**Live demo: [backfill-decision-desk-demo.tanglement.dev](https://backfill-decision-desk-demo.tanglement.dev)**

All clinics, patients, payers and numbers are invented.

![The advice for a bad load: size, cost, end time and reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backfill-decision-desk/docs/screenshot.png)

## Try it

1. Read the blue box. Heart monitors sent wear time in days instead of hours for 13 days. The advice is 8 tables on a Medium warehouse for 58.6 credits.
2. Press **Rehearse all three**. Rerunning only the bad days leaves 746 wrong and 312 doubled rows. A full refresh loses 25,407 rows of history. This plan leaves none.
3. Set **Most credits you will sign off** to `50` and press Enter. The advice moves to Small, and names the two products that will now be late.
4. Under **If you wait**, press **Use this start** on Saturday. Two bad days are gone from landing by then, and the plan says which products stay wrong.
5. Press **Reset sample data**. Under **If a job dies half way**, press **Stop it half way**, then **Resume from this job**.

## What it does

| Part | What it does |
|---|---|
| Blue box | One recommendation with its reasons. It follows the start, the credit limit and landing's retention |
| What each way of repairing it leaves behind | Runs two common habits and this plan, and counts wrong, doubled, lost and changed rows |
| What runs, in this order | Jobs by earliest deadline, around the nightly load. Select a table to see why, read its SQL or change it |
| Who to tell | Every product with its deadline, what to do with it, and a message for its owner |
| If you pay more, If you wait | Five warehouse sizes, and later start days |
| If a job dies half way | Kills a job after its delete, shows what may still go out, and resumes |
| Open your dbt project | Plans on your own `manifest.json`, and optional `run_results.json` |

## Why it is built this way

- **Dates come from the SQL, not from a guess.** A 28-day average stays wrong for 27 days after the last bad day, and a monthly table needs the whole month. Tables that never read the bad column are left alone.
- **How a table loads decides how it is repaired.** Rerunning an append adds rows twice, and a merge cannot remove a row that should not exist. So days are deleted and written again in one transaction.
- **Sent data is never overwritten.** A table marked as sent gets a dated correction table next to it.
- **It says what it cannot fix.** Days that landing has deleted, snapshots, and SQL it cannot follow are named. Unreadable SQL counts as fully bad.
- **The plan is checked, not trusted.** The rehearsal runs the runbook's own SQL and compares every table with a clean build. Any wrong row it did not announce is shown in red.

![What three repair plans leave behind after the rehearsal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backfill-decision-desk/docs/detail.png)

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
| SQL parsing and rehearsal | DuckDB 2.0, in memory |
| Screen | React 18, TypeScript, Vite |
| Sample project | dbt, 13 models, compiled with dbt-duckdb |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build && npm test)
ruff check src tests && pytest -q
python -m uvicorn backfill.main:app --port 8080
```

## Technical details

- **Privacy:** the browser keeps the project and sends only models, sources and exposures. The server stores nothing, so visitors cannot see each other's work and a restart loses nothing.
- **Your own SQL:** only a single SELECT is accepted. The rehearsal has no file or network access, 96 MB of memory and a 20 second limit, and one runs at a time.
- **Rehearsal data:** it covers the sample landing tables only. Your own project gets the full plan and the runbook, but no rehearsal.
- **Assumptions you can change:** price per credit, nightly load, history, and how much faster each larger size is (1.7 times). Credits per hour double with each size, from 1 for X-Small to 16 for X-Large.
- **Limits:** up to 1,500 models. SQL is read with DuckDB's grammar, so some warehouse dialects count as fully bad.
- **Tests:** date windows, schedules and advice were worked out by hand first. Others rehearse several faults, a half-dead job, hostile SQL and two visitors at once.
- **Not included:** running anything on your warehouse, sign-in, and sending the messages.
