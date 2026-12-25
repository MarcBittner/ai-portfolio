# CRM sync with a SQL console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://crm-sync-sql-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Teams that keep contacts in two systems have trouble asking one question across both. This app
pulls contacts from two simulated CRM APIs into one store and answers questions about their
product usage with SQL.

**Live demo: [https://crm-sync-sql-console.demo.tanglement.ai](https://crm-sync-sql-console.demo.tanglement.ai)**

All contacts and usage events are invented.

![The sync report and a query result on one page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crm-sync-sql-console/docs/main.webp)

## Try it

1. Open the page on a new database and press the first **Full sync** button. The report shows 12 pages, 2,411 records fetched, 2,397 saved, 11 duplicates dropped, 3 rejected for having no email and 1 retry after a rate limit.
2. Press the second **Full sync** button. Stored contacts rises to 4,797.
3. Press **Incremental** beside the first button. It fetches 0 records, because the invented data does not change.
4. Press **People in both CRMs (cross-source match on email)**, then **Run query**. The answer is 1199.
5. Replace the query with `DELETE FROM events` and press **Run query**. The page shows that only SELECT and WITH queries are allowed.

## What it does

It is one page with two numbered parts.

| Part | What it does |
|---|---|
| Sync the APIs | Run a full or incremental sync for either source; see counts and a log; a history of recent runs sits below |
| Ask a question in SQL | Pick one of four sample queries or write your own over the usage events and synced contacts |

The two sources page and name their fields differently. The app maps both to one contact shape and
lowercases email addresses, so a person can be matched across sources. The samples cover a join,
that match, a running total and contacts with no usage.

## Why it is built this way

- **Duplicates are dropped within a run.** The sync remembers the source id of each record it keeps and writes by source and id. The limit: a person whose email is saved from both sources is stored twice, and you match them by email in SQL.
- **A rate limit is retried.** The app waits and tries the page again, up to three times. The limit: if the source still refuses, the request fails and nothing from that run is saved.
- **The SQL box only reads.** It takes one statement that starts with SELECT or WITH, and the database refuses actions other than reading and calling functions. The limit: it also refuses harmless queries that start with a comment or hold a semicolon inside quotes.
- **Long queries have a time check.** Every 20,000 database steps the app looks at the clock and stops a query that has run past 4 seconds, and the page shows at most 200 rows. The limit: a query made of a few slow steps can run far longer, and one function call can build a very large value in memory.

![A refused statement under the SQL box](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crm-sync-sql-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Two simulated CRM APIs] --> S[Sync: retry, map, dedupe]
  S --> D[(SQLite file)]
  G[Generated usage events] --> D
  B[React page] --> F[FastAPI]
  F --> S
  F --> Q[SQL guard]
  F --> D
  Q --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Store | SQLite from the standard library, in a local file |
| Page | React and TypeScript, bundled with esbuild |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer, Node.js and npm. From a clone of the repository:

```bash
cd projects/crm-sync-sql-console/web
npm install
npm run build -- --outfile=../src/syncdesk/static/app.js
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn syncdesk.api:app --app-dir src --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Data:** 300,000 usage events are generated when the app creates its database file. The file sits in the system temporary folder unless `DB_PATH` names another place.
- **API:** the page's data calls are `GET /api/state`, `POST /api/sync` and `POST /api/sql`.
- **Tests:** they cover the retry, the duplicate and missing email rules, incremental sync, the match across sources, the SQL guard and the HTTP flow.
- **Privacy:** the server code does not save the queries you type.
- **Not included:** real CRM connections, a scheduled sync, deletion of contacts removed at the source and sign-in.
