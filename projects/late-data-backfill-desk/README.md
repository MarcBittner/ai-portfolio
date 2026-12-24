# Late Data Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://late-data-backfill-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

For the data engineer of a news site. The weekly report is built from page views, signups and ad
revenue. Some files come late, and partners correct old numbers. This desk finds the days that are
wrong now, rebuilds only those, and checks the result before the report changes.

**Live demo: [late-data-backfill-desk-demo.tanglement.dev](https://late-data-backfill-desk-demo.tanglement.dev)**

The site, its articles, visitors and ad networks are invented.

![The plan for a late file: 17 marked table days and the reason for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-data-backfill-desk/docs/screenshot.png)

## Try it

1. Press **Plan the rebuild**. 404 page views came 17 days late. The grid marks 17 of 145 table days, up to six days after the views themselves. Press a marked cell for the reason and the SQL.
2. Press **Run and crash halfway**. The job stops inside a step. That step is undone, and the report keeps its old numbers.
3. Press **Resume**. Finished steps are left alone, so no row is counted twice.
4. Press **Compare with a full rebuild**. The plan leaves 0 wrong rows. The nightly job of this example rebuilds the last 3 days and leaves 419.
5. Press **Publish**, then choose **Ad revenue after an export change** and press **Plan the rebuild**. The file is held, because its amounts look like cents.

## What it does

| Part | What it does |
|---|---|
| Files that came in today | Four sample files, or your own page views or ad revenue, pasted as CSV |
| Which days of which table | A grid of the plan, with the reason and the SQL for each marked cell |
| Is the result right? | Wrong rows left by the plan and by the nightly job, against a full rebuild |
| What readers of the weekly report will notice | Old and new numbers by week and by article |

## Why it is built this way

- **The plan comes from the data, not from a fixed window.** The desk builds sessions and signup credit for the affected visitors before and after the file, and takes the days that differ. So a session across midnight or a signup six days later is found. The later tables follow day by day and may include a day that ends up the same.
- **A crash leaves no half day.** Deleting a day, writing it again and noting it in the ledger are one transaction. The tables live in memory, so a restart of the server means that the run starts over.
- **Loading a file twice is safe.** Rows have a key. A known row changes nothing, and a changed row replaces the old one and marks both its old and its new day.
- **Publishing needs the proof.** The desk builds the whole report a second time and compares it row by row. With one wrong row the publish step refuses. Both builds use the same SQL, so this finds a missed day and not a wrong rule. On a large warehouse, a full rebuild for each file costs too much: compare a sample.
- **A valid file can still be wrong.** A file is held when its middle amount for a network is more than 20 times above or below the usual day. A smaller mistake passes, and so does one bad day among good ones.

![The plan leaves 0 wrong rows, the nightly job 419, and the weekly numbers that change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-data-backfill-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[CSV file] --> C[File check] --> R[(Raw tables, before and after)]
  R --> P[Plan: days that differ] --> S[(Staged copy and ledger)]
  R --> T[(Full rebuild)]
  S --> X{Same rows?}
  T --> X
  X -->|yes, one transaction| L[(Live report)]
```

## Stack

| Layer | Choice |
|---|---|
| Warehouse | DuckDB in memory, one database a visitor |
| Service | Python, FastAPI, Pydantic, Uvicorn |
| Page | TypeScript, React, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t late-data-backfill-desk .
docker run --rm -p 8080:8080 late-data-backfill-desk
```

Tests, with Python 3.11 and Node 22:

```bash
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Data:** five weeks from a fixed seed, with 40,575 page views, 330 signups and three ad networks. Days are UTC.
- **Tables:** `sessions`, `signup_credit`, `ad_revenue`, `article_day` and `article_week`. The SQL is in `src/backfill/models.py`.
- **Privacy:** a column that the contract does not name, such as an email address, is not loaded. Files stay in memory and in your browser tab.
- **Shared use:** the server keeps five warehouses at a time. The browser holds the list of published files, so a warehouse can be built again after a restart. **Reset sample data** starts over.
- **Tests:** hand-made cases for midnight, the 7-day limit, restated revenue and crashes, and random files checked against a full rebuild.
- **Limits:** a file may have 1 MB and 20,000 rows. Six files, 4 MB together, can be published before a reset.
- **Not included:** a scheduler, a cloud warehouse, streaming loads, sign-in, and deleting rows by file.
