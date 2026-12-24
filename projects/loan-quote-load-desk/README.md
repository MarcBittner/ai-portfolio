# Loan and Quote Load Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-quote-load-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A data team at a loan and insurance marketplace must know each morning whether the report can
be sent. Overnight files arrive with a renamed column, repeated records and impossible values,
and a load can die half way. This app loads the files, stops or sets aside what is wrong, and
says whether the report can go out.

**Live demo: [loan-quote-load-desk-demo.tanglement.dev](https://loan-quote-load-desk-demo.tanglement.dev)**

All borrowers, lenders, loans and quotes are invented.

![The load desk after the 2 March files, with the report trusted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-quote-load-desk/docs/main.webp)

## Try it

1. Open the page. The red banner says **Do not send the report**, because all three sources are more than 24 hours old.
2. Press **Load 2 March files**. The run is stopped: the lender file renamed a column, so nothing was loaded.
3. Press **Map apr_pct to apr**, tick **Kill the worker mid-load** and press **Load 2 March files**. The run fails and is rolled back.
4. Untick **Kill the worker mid-load** and load again. The banner turns green, 27 applications are added, and 2 bad rows appear under **Rows set aside**. Load once more: 0 applications are added.
5. In **Borrower credit band**, choose **as it is now**. Three borrowers moved to a better band, so their earlier applications move too.

**Start over** gives you yesterday's load again.

## What it does

| Part | What it does |
|---|---|
| Nightly load | Runs the load and lists the last 8 runs with their results |
| Freshness | How old each source is, against a limit of 24 hours |
| Data tests on the model | Five tests, such as one row per application |
| Loan funnel by credit band | Applications, offers, funded loans and average best rate |
| Rows set aside | Each bad record with the rule it broke |
| The SQL that ran | The six SQL files, readable on the page |

## Why it is built this way

- **A renamed column stops the load.** The lender file's columns are compared with the expected list before a row is written, and a person confirms the new name. Only the lender file is checked this way, and the button knows only this one rename.
- **A failed load leaves the tables as they were.** The load is one database transaction. Eight tables were the same before and after a failure that came once borrower history was written. The failure is an error raised inside the app, not a machine that loses power.
- **Loading the same files twice adds no rows.** Events, offers and quotes are matched by ID. An offer sent again under a new ID is counted as another offer.
- **A bad row is set aside, and the rest loads.** Two rules exist: funding dated before the application, and a rate that is missing, not above 0, or above 36 percent. Other mistakes get through: insurance premiums 100 times too high still gave a trusted report.
- **The report can show borrowers as they were.** Each application points at the borrower version that was true that day. Only the state and the credit band are kept as history.

![Rows set aside, borrower history and the SQL that ran](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-quote-load-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Invented files] --> S[Column check] --> T[Staging tables]
  T --> Q[Quality rules]
  Q -->|bad| X[Rows set aside]
  Q -->|good| M[(DuckDB: borrower, application and quote tables)]
  M --> R[Report, tests and freshness]
  R --> A[FastAPI] --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one HTML page |
| Data | DuckDB in memory |
| Model | SQL files in `src/loadq/sql`, with borrower history as type 2 rows |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/loan-quote-load-desk`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn loadq.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Verdict:** the report is trusted when the three sources are inside 24 hours and the five tests pass. The clock is fixed at 3 March, 07:00.
- **Privacy:** there is no sign-in. Each browser tab gets its own copy of the data under a random ID. The last 6 copies are kept, and a restart clears them.
- **Tests:** cover the renamed column, rollback and retry, a repeated load, bad rows, borrower history and visitor separation.
- **Not included:** a scheduler, a message stream, alerts, sign-in, a permanent warehouse.
