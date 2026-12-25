# Payer authorization change desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-authorization-change-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A physician group needs to know, before a patient arrives, whether the health plan has approved the visit. This screen lists upcoming visits whose latest approval is missing, denied, pending, used up or ending too soon. It also shows that list surviving two changes: the payer's new file format and a database change while the app is in use.

**Live demo: [payer-authorization-change-desk.demo.tanglement.ai](https://payer-authorization-change-desk.demo.tanglement.ai)**

The patients and data are invented.

![The visits at risk screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-authorization-change-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Visits at risk** reads 25 of 40, each with a reason under **State**. Click a patient's initials: the record opens and the **Activity log** records it.
2. Press **Load with old reader**. The 6 rows of the payer's new file are held back. This button stands in for a reader that does not know the new layout.
3. Press **Load with new adapter**. 1 authorization is added, 3 are updated and the count drops to 21. Two rows stay held back.
4. Press **1. Expand**, then **3. Drop old column**. The drop is refused because rows are not yet copied.
5. Press **2. Backfill a batch** three times, then **3. Drop old column**. It now succeeds, and the message says the response other systems read is unchanged.

## What it does

| Part | What it does |
|---|---|
| Visits at risk | By default, upcoming visits that are denied, pending, expiring first, out of units or without an authorization. |
| Payer changed its file format | Loads the new file and lists held rows with a reason. |
| Change the schema while in use | Three steps that move one units column to two. |
| Activity log | Up to 12 recent entries: opened records, payer files and schema steps that ran. |

## Why it is built this way

- **The new layout is translated into one internal shape.** An adapter maps the payer's fields before an authorization is stored. Limit: there is one adapter, for one invented layout.
- **Doubtful rows are held with a reason.** The new adapter holds a row for an unknown decision code or a member not on the roster. Limit: a row with more units used than approved is stored.
- **Schema changes run in three steps.** Add columns, copy rows in batches of 15, drop the old column. Each step compares the old response before and after, and rolls back if it differs. Limit: the check covers that one response.
- **Payer file writes go to both column sets while both exist.** A payer file can arrive in the middle of the change. Limit: the backfill writes the new columns only.

![The same screen after the payer file and the schema change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-authorization-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  F[Payer file in code] --> D[Adapter and checks]
  A --> D
  D --> P[(PostgreSQL)]
  A --> M[Expand, backfill, drop]
  M --> P
  P --> V[Old response for other systems]
```

## Stack

| Layer | Choice |
|---|---|
| Web | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | PostgreSQL 15, SQLAlchemy, Alembic |
| Tests | pytest against a real PostgreSQL |

## Run it

Needs Python 3.11 or newer, Node 20 or newer and an empty PostgreSQL database. Starting the app wipes its tables.

```bash
cd projects/payer-authorization-change-desk
cd web
npm ci
npm run build
cd ..
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user@localhost/authdesk
pytest -q
python -m authdesk                        # open http://127.0.0.1:8080
```

## Technical details

- **Contract:** `GET /api/v1/authorizations` is what existing readers use. Its model rejects extra fields.
- **One writer:** requests that change data take a database lock, so a schema step does not interleave with a payer file.
- **Privacy:** the list shows initials. Opening a record shows the full name and is logged. There is no sign-in, so visitors share the data.
- **Data:** forty invented members with dates set around 1 March 2027. It resets when the app starts.
- **Tests:** they cover the blocker reasons, loading the same file twice and a payer file before and during the schema change. Without `DATABASE_URL` they are skipped.
- **Not included:** user roles and real payer formats.
