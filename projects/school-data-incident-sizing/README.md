# School data incident sizing

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://school-data-incident-sizing-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

Schools read their attendance numbers every morning, and families get phone calls because of
them. One bad overnight file can make those numbers wrong. This app checks each night's load,
holds yesterday's figures when a check fails and counts who is affected.

**Live demo: [school-data-incident-sizing-demo.tanglement.dev](https://school-data-incident-sizing-demo.tanglement.dev)**

The schools, students and attendance records are all invented.

![Held attendance figures with an alert naming the root cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/school-data-incident-sizing/docs/main.webp)

## Try it

1. Open the page. It reads that publishing stopped, and chronically absent students is held from yesterday. Without the check it would have read 648 instead of 515.
2. Read the alert under the cards. It names the renamed code, 279 bad rows at 3 schools and 133 families who would have been called for no reason.
3. Press **Apply fix and re-run**. All checks pass and today's numbers are published.
4. In **Last night's problem** pick **One region's files were delivered twice**. Attendance without the check would have read 105.03%.
5. Pick **Two schools sent no file**. The alert shows 15 students who need a call and would have been missed.

## What it does

| Part | What it does |
|---|---|
| Figure cards | Three numbers, marked as published today or held from yesterday |
| Alert | Where the load broke, the cause, the fix and the size of the damage |
| Load checks | Three checks with their SQL and failing row counts |
| Semantic layer | What each number means and which reports read it |
| Ticket | Text to copy into a task board |

## Why it is built this way

- **One query defines each number.** The cards and the damage count run the same SQL definitions. The sentences describing them are written separately.
- **A failed check holds all three figures.** Yesterday's number is old but has not absorbed the bad rows.
- **Damage is measured by fixing the load.** The app applies the known fix and compares results, so it counts students wrongly flagged, not only bad rows.
- **The checks cover three kinds of fault.** Duplicate rows, unknown codes and missing rows are caught. A wrong but known code would pass.

![The size of the damage for a load that was delivered twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/school-data-incident-sizing/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Seed data and injected fault]
  S --> T[Staging view]
  T --> C[Three checks]
  T --> M[Metric definitions]
  C --> I[Fix, compare and alert]
  M --> I
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI |
| Warehouse | DuckDB in memory, with the SQL in files |
| Page | One static HTML file |
| Model | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn schooldata.app:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Data:** 1,800 students, 12 schools and 20 school days, built the same way on each run.
- **Unknown codes:** the staging view counts them as not present, which is why a check watches for new ones.
- **Caching:** results are cached by problem and fix, and nothing is written to disk.
- **Not included:** real source systems, scheduling, alert delivery, sign-in and a connection to a task board.
