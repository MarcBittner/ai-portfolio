# Settlement Report Tie-Out and Tune-Up

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://settlement-report-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A company that runs prepaid card programs for partners gets a settlement file from its card
processor. When the internal report disagrees with that file, someone has to find out why. This
app shows which program-days disagree, lists the transactions behind each gap, and works through
the fixes a report developer would make next.

**Live demo: [settlement-report-desk-demo.tanglement.dev](https://settlement-report-desk-demo.tanglement.dev)**

All programs, transactions and amounts are invented.

![The tie-out screen with a broken program-day and the transactions behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/settlement-report-desk/docs/tie.webp)

## Try it

1. On **Settlement tie-out**, read the counts: 270 program-days, 41 do not tie. Press the first row. The transactions behind the gap appear, and their effects add up to it.
2. Change **Date a transaction belongs to** to **Authorised date (change request)**. The late postings drop out and 5 breaks remain.
3. Open **Report tune-up** and press **Run both**. The old and new report views run, with their times, their query plans and a check that the rows match.
4. Pick **Input: ' OR '1'='1** and press **Run search**. The old function returns six programs. The parameterised one returns none.
5. Open **Change request** to see the user story, the questions asked and the acceptance checks run against the data.

## Screens

| Screen | What it does |
|---|---|
| Settlement tie-out | Ledger against processor file by program and day, with the lines behind each break |
| Report tune-up | A slow view next to its rewrite, and a leaky search next to its fix |
| Change request | A user story, acceptance checks and a change note |
| Data model | The star schema, row counts, and measures with their DAX |

## Why it is built this way

- **The gap is explained by rows, not by a guess.** Totals come from one SQL function and line issues from a second one that matches processor references. The screen shows the amount the lines do not account for. It knows three planted faults, and a new kind of fault would need its own rule.
- **A rewrite counts only if the rows match.** The tune-up hashes both results and compares them. That check covers the 14 days shown, not other date ranges.
- **The leak is run, not described.** The old function builds SQL from text. It runs as a role limited to reading, in a read-only transaction, and visitors pick from three fixed inputs. A role that can read other schemas would widen what such a bug exposes.
- **A change in meaning is a switch before it is a default.** Counting by authorised date changes what each day means, so the posted date stays the default. No rows are edited.

![The tune-up screen with both query plans and the search leak](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/settlement-report-desk/docs/tune.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A -->|psycopg| P[(PostgreSQL)]
  P --> F[Fact and dimension tables]
  P --> L[Processor file lines]
  P --> R[Tie-out, line issue and report views]
```

## Stack

| Layer | Choice |
|---|---|
| Data | PostgreSQL 17: star schema, SQL and PL/pgSQL functions, views, a covering index |
| App | Python 3.12, FastAPI, psycopg 3 |
| Screens | One HTML page with plain JavaScript |
| Tests | pytest against a real PostgreSQL |

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/reportdesk
pip install -e '.[dev]'
pytest
uvicorn settlement_report_desk.app:app --port 8080
```

The tests drop and rebuild the `bi` schema in that database. The Dockerfile builds the same app with its own database inside.

## Technical details

- **Data:** about 37,000 ledger rows for six programs over 45 days, built by SQL from fixed hashes, so each install gets the same rows.
- **Planted faults:** a posting job that ran late on three nights, two batches loaded twice and three days of reversals that did not reach the ledger.
- **DAX:** the measures are written for a Power BI model over the same tables. They are not run or tested here, and no Power BI file is included.
- **Privacy:** the app stores nothing about visitors and has no sign-in.
- **Limits:** tune-up times depend on the machine and are reused for one minute. The SQL is PostgreSQL and would need changes for SQL Server.
