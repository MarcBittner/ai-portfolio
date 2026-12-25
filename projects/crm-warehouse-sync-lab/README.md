# CRM warehouse sync lab

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Sales teams with deals in two systems get different names, stages and formats for the same
customers. This app pulls deals from two simulated CRM APIs into one SQL warehouse, matches the
accounts and lets you query them next to 300,000 rows of activity.

There is no hosted demo for this project; start it locally with the commands under Run it.

All companies, deals and activity are invented.

![The sync report for both sources above the SQL console](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crm-warehouse-sync-lab/docs/main.webp)

## Try it

1. On a freshly started server, press **Full sync**. It reports 1022 deals across 24 matched accounts. The first source returns 3 pages with 15 records rejected for having no account; the second returns 5 pages with 13 rejected for an unknown stage.
2. Press **Reset warehouse**, tick **make both APIs return 429 every 3rd call** and press **Full sync** again. The totals are the same, and the last column counts the calls that were retried.
3. Press **Change some records, then incremental sync** once. The first source fetches 5 records and updates 4; the second fetches 6 and updates 5. Each rejects one.
4. Press **Accounts in both CRMs**, then **Touches per open deal, 300k activity rows**. The second joins open deals to the activity rows.
5. Replace the query with `DELETE FROM deals` and press **Run (read-only, 4 s budget)**. The console refuses it.

## What it does

It is one page with a sync panel, a SQL console and a sync history.

| Part | What it does |
|---|---|
| Sync the two CRMs | Full or incremental sync, with an optional simulated rate limit |
| Ask the warehouse | Five ready-made queries or your own SQL |
| Sync history | One row for each source that finishes a run |

## Why it is built this way

- **Each source has its own mapping.** A function per source turns its records into one deal shape, gives stages one set of names; the second source's text amounts become numbers, or stay empty. The limit: accounts are matched on a domain, built for the first source from the company name by lowercasing it and keeping only the letters a to z and digits, so different spellings can make two accounts, or two names can share one.
- **A rate limit is retried.** The client tries up to four more times and adds up a doubling wait without sleeping. The limit: if a source still refuses, it reports an error and saves nothing from that run.
- **Re-running a sync does not duplicate deals.** Rows are written by source and record id, and each source keeps the time of the newest change saved. The limit: a deal removed at the source stays in the warehouse.
- **The SQL box only reads.** It takes one SELECT or WITH statement, turns on SQLite's read-only mode, returns at most 200 rows and checks a 4 second budget between steps. The limits: after a query reaches the database, even one with a mistake, syncing fails, and pressing **Reset warehouse** restores it; some harmless queries are refused, such as one that holds the word create; and one function call can use a lot of memory.

![A refused statement in the SQL console](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crm-warehouse-sync-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Two simulated CRM APIs] --> S[Sync: retry, map, write]
  S --> D[(SQLite in memory)]
  G[Generated activity rows] --> D
  B[Browser page] --> F[FastAPI]
  F --> S
  F --> Q[SQL console checks]
  Q --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Store | SQLite from the standard library, held in memory |
| Page | One HTML file with its script inline |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. From a clone of the repository:

```bash
cd projects/crm-warehouse-sync-lab
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn crm_sync.api:app --app-dir src --port 8080
```

Then open port 8080 on your own machine. At present two of the nine tests fail: each expects a count
of saved records that the sample data does not give, because some records are rejected by design.

## Technical details

- **Data:** 600 deals from the first source, 450 from the second and 300,000 activity rows, all generated in code. The warehouse is rebuilt when the server starts.
- **Shared state:** one warehouse serves whoever is using the server.
- **API:** the data routes are `GET /api/queries`, `/api/log` and `/health`; `POST /api/sync`, `/api/reset` and `/api/sql`.
- **Tests:** they cover paging, account matching, incremental sync, rate limits, empty amounts and the read-only console.
- **Privacy:** the server code does not save the SQL you type.
- **Not included:** real CRM connections, a real data warehouse, a scheduled sync and sign-in.
