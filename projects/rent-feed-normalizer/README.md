# Rent feed normalizer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rent-feed-normalizer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Property managers get rent lists in whatever shape each system exports. This app turns three
sample files into one table, lists the rows it refused and answers queries.

**Live demo: [rent-feed-normalizer-demo.tanglement.dev](https://rent-feed-normalizer-demo.tanglement.dev)**

All properties, units and rents are invented.

![Three feeds loaded with the refused rows listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rent-feed-normalizer/docs/main.webp)

## Try it

1. Press **Reset**, then **Run feed A**. Six units go in and two rows are refused, each with a reason.
2. Press **Run feed B**, then **Run feed C**. The run table shows rows inserted, updated and rejected.
3. Press **Run all three again**. Nothing is inserted or updated. Unchanged and older rows are skipped, and bad rows are refused again.
4. Press **Run query**. Change "vacant" to "occupied" in the box and run it again.
5. Press **Add 200,000 units**, then **Query without index** and **Query with index**, and compare the two times and plans.

## What it does

| Part | What it does |
|---|---|
| Load the feeds | Runs a CSV file, a JSON list or a pipe file through the same rules |
| Rows the pipeline refused | Shows the feed, line, reason code and detail |
| Ask the GraphQL API | Returns properties, units and past runs |
| Does it hold at scale? | Times one query with and without an index |

## Why it is built this way

- **The bad sample rows are kept with a reason.** Each is stored with the feed, line and original values. The limit: some other malformed input stops the load.
- **Rows are matched by property and unit number.** So 0101 and 101 are one unit. The limit: unit numbers written another way can fail to match.
- **An older date does not overwrite a newer one.** The limit: two different rows with the same date leave whichever loads last.
- **The table has its own checks.** It rejects a zero or negative number as a rent, and a status outside its list. The limit: it does not check that a rent is sensible.

![The same query planned with an index on a large table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rent-feed-normalizer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Load pipeline]
  F[Three sample feeds] --> P
  P --> N[Field rules]
  N --> D[(SQLite in memory)]
  A --> G[GraphQL API]
  G --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| API | GraphQL through Strawberry |
| Database | SQLite in memory |
| Page | One HTML file with its own script |
| AI | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/rent-feed-normalizer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn rentfeed.api:app --port 8047   # open http://127.0.0.1:8047
```

## Technical details

- **Formats:** the sample dollar strings, cents and European decimals become cents. A large European amount with no thousands dot is misread.
- **State:** the data is shared by visitors and lost on restart. **Reset** clears units, runs and refused rows.
- **Scale:** generated units are left out of the property totals and averages. A unit list can include them.
- **GraphQL:** the endpoint is `/graphql`.
- **Not included:** file upload, sign-in and storage that lasts.
