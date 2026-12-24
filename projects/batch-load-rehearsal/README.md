# Batch Load Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://batch-load-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A data load can finish without an error and still store the wrong thing: an old file replaces a
corrected lab result, or a deleted record comes back. This app runs tonight's files through your
load rule in a copy, six ways, and shows which answers would be wrong before production changes.

**Live demo: [batch-load-rehearsal-demo.tanglement.dev](https://batch-load-rehearsal-demo.tanglement.dev)**

The maker, its batches, its files and its patients are invented.

![The verdict, the load rules and the six runs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/batch-load-rehearsal/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says **Do not load yet**: batch `EB-26-0317` would read "Shipped, tests passed", but the newest lab result failed. Open **Normal run** to see the record.
2. Pick **Newest version wins, deletes remove the row**. Five runs are correct. **Backfill of old files** still brings back a complaint that was erased. Pick **Newest version wins, deletes leave a marker**, and the six runs are correct.
3. Settle the questions: **Read good_units as units_good**, **Load without it and show the gap**, **It is EB-26-0317**.
4. Press **Load into production**, then **Run the same load again**. The second run adds, changes and deletes 0 records.
5. Press **Write the answer for the client**. It names the failed test and the record behind each sentence.

## What it does

| Part | What it does |
|---|---|
| The load rule and its six runs | Runs your SQL on retries, a crash, another order, a backfill and a rebuild, and lists each wrong record |
| Questions about tonight's files | Renamed or new columns, empty feeds, unknown batch numbers, unreadable rows, one version with two contents |
| What the table says about each batch | The answer before and after, and the batch's life with file and line |
| Tonight's files, or your own | Edit, remove, paste or read in files shaped like the five feeds |

## Why it is built this way

- **The rule does not judge itself.** `agreement` in `engine.py` works out the right table in Python: highest source version wins, deleted means gone. Each run of the SQL is compared with it. Limit: it trusts the version numbers the sources send.
- **Deletes need a marker.** A rule that removes the row passes five runs and fails the backfill, because the old copy has no newer version to lose to. A marker that still holds details is reported. Limit: the id of an erased record stays.
- **Unclear input becomes a question.** A likely match is shown with its evidence and waits until someone picks it. Until then its rows stay out and the server refuses the load with a 409. A batch that may miss held filling, lab or cold-store rows says so. Limit: a mistyped number that matches a real batch raises no question.
- **Patient fields stop at the door.** Name, birth date and message are listed as dropped in `feeds.py`, so they reach no table and no model. Limit: a complaint's category is kept as typed.
- **A model may word the note, code decides if it is shown.** A sentence with a number that is not in the records it cites, or a note that leaves out a failed limit or calls it passed, is refused. Limit: the check covers numbers, record ids, limits and a short list of words, not each shade of meaning.

![The batch after the load, with the failed lab test and the note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/batch-load-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files, rule, decisions] --> A[FastAPI]
  A --> F[feeds.py: read, check, ask]
  F --> E[engine.py: six runs in DuckDB]
  F --> W[agreement in Python]
  E --> C[compare]
  W --> C
  C --> B
  A --> N[note.py: facts] -->|optional| M[Language model] --> K[checks] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Load rules and batch answers | SQL in DuckDB, in memory |
| API and checks | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/batch-load-rehearsal
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn loadrehearsal.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no visitor file. The browser stores the work and sends it with each request, so a restart loses nothing.
- **Your SQL runs fenced in:** an in-memory database with file and network access off, 48 MB, one thread, and 6 seconds for the six runs. Only INSERT, UPDATE, DELETE and MERGE are accepted.
- **Limits:** 20 files, 3000 rows, two rehearsals at a time. The rest wait up to 15 seconds.
- **Model:** set `LLM_GATEWAY_URL` to an address that speaks the OpenAI chat format, with `LLM_API_KEY` and `LLM_MODEL` if it needs them. Without it, or when it fails, a fixed wording is used and the screen says so.
- **Tests:** the number of wrong records for each rule was worked out by hand from the sample files.
- **Not included:** a connection to a cloud warehouse, a scheduler, sign-in, and removal of an erased person from the raw files. "Production" here is a table rebuilt from the sample files. The rules are DuckDB SQL and were not run on other warehouses.
