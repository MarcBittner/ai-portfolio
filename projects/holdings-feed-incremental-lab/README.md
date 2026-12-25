# Holdings Feed Incremental Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://holdings-feed-incremental-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

An investment data team gets position files every day, and some rows are wrong or repeated.
This app loads them, sets bad rows aside with the reason, and passes on only what changed.

**Live demo: [holdings-feed-incremental-lab-demo.tanglement.dev](https://holdings-feed-incremental-lab-demo.tanglement.dev)**

All holdings and prices are invented.

![The run log, quarantine and downstream changes after loading feeds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/holdings-feed-incremental-lab/docs/main.webp)

## Try it

The data is shared by all visitors, so start with **Reset**.

1. Press **Reset**, then **Load batch 1**, then **Load batch 2**. The quarantine table lists four bad rows, each with the rule that stopped it. The run log counts one duplicate.
2. Press **Load batch 3**, then **Replay batch 2**. The new run log line reads replay, with 0 inserted and 0 updated.
3. Click a row in the quarantine table. The lineage panel shows what the raw, quarantine, curated and downstream layers hold for it.
4. Press **Pipeline review**. Both load styles give the same curated result. The page reports 51 rows scanned for the incremental one and 86 for a full refresh, without counting the curated rows the incremental load compares against.

## What it does

| Part of the page | What it does |
|---|---|
| Load buttons | Run one of three fixed daily files through the pipeline |
| Run log | Counts rows in, quarantined, duplicate, inserted, updated, unchanged and scanned for each run |
| Quarantine | Holds rows that failed a check, with the rule name and a short detail |
| Downstream changes | Lists the inserts and updates that other teams would receive |
| Lineage | Follows one holding from raw row to published change |
| Pipeline review | Runs the three files both ways and prints four written recommendations |

The checks look for a missing price, a negative quantity, a security missing from the reference list, and a price far from its reference price.

## Why it is built this way

- **One curated row per portfolio and security.** The curated table has that pair as its primary key, so replaying a file does not add a second position. The limit: the load does not catch two different quantities for the same pair inside one file.

- **Bad rows are kept, not dropped.** A row that fails a check is written to the quarantine table with the name of the first rule it broke. The limit: there are four rules, so other kinds of bad data pass.

- **Old files do not undo new ones.** The load behind the buttons skips a row dated before the curated one and counts it as unchanged. The limit: the full refresh used in the review has no date check.

![The lineage of one holding and the comparison of the two load styles](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/holdings-feed-incremental-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three daily files] --> R[Raw table] --> C{Checks}
  C -->|fail| Q[Quarantine]
  C -->|pass| M[Merge into curated table]
  M -->|inserts and updates| D[Downstream changes]
  M --> L[Run log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, served by Uvicorn |
| Data | DuckDB held in memory, with the transformations written in SQL |
| Screen | One HTML page with its own script, no framework |
| Tests | pytest, including a replay test and an API walk |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn lab.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** three fixed batches built in `feeds.py`. Batch 2 carries a changed quantity, bad rows and a repeated row.
- **Code:** `pipeline.py` holds the load, checks, merge, lineage and review.
- **Privacy:** there is no sign-in and no upload. The one database is shared by every visitor.
- **Limits:** state is lost on restart. The page offers three batches, and **Replay batch 2** loads batch 2 as new data if you press it before **Load batch 2**.
- **Tests:** they cover the checks, replays of older batches, lineage, and incremental against full refresh.
- **Not included:** reading files from storage, scheduling, a warehouse.
