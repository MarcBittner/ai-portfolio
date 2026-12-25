# One trusted member record from two banking systems

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-record-sync-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A credit union takes on a second bank. Both systems hold people, sometimes the same person, and
some rows are wrong. This app copies over what changed, holds back rows that fail a check, and
merges the rows it accepts into member records.

**Live demo: [member-record-sync-demo.tanglement.dev](https://member-record-sync-demo.tanglement.dev)**

All members, accounts and balances are invented.

![A pipeline run with rows held back and the merged member records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-record-sync/docs/main.webp)

## Try it

1. Press **Reset sample data**. The count of changes waiting is 70.
2. Set **Bank feed** to down and press **Run pipeline**. The run shows Failed, the later activities are Skipped and no member record is built.
3. Set **Bank feed** to healthy and press **Run pipeline** again. The core copy shows Reused, member records appear and three rows sit under **Data quality alerts**.
4. Press **Load next day's changes**, wait for six changes to show, then press **Run pipeline**. A balance that jumped is held as a fourth alert.
5. In the C-0007 row, change the value to ben.fischer@example.com and press **Release**. Then press **Tune the lookup** to compare one query without and with an index.

## What it does

| Part | What it does |
|---|---|
| Pipeline run | Each activity with its status, attempts, row count and note |
| Data quality alerts | Held rows with the problem, the owning team and a box for the corrected value |
| Trusted member records | The merged records and the source rows each one came from |
| Column profile | Filled share and distinct values for six member fields of the loaded rows |
| Query tuning | One lookup timed before and after adding an index |

## Why it is built this way

- **The bookmark moves at the end of a good run.** Each source has a marker for the last row taken. It advances in the final activity, so a run that fails earlier leaves it where it was.
- **A run marked failed resumes.** After a bank timeout, the next run reuses the activities that succeeded and repeats the rest. Changes that arrived in between for a reused copy wait for the run after.
- **A bad row is held and the others load.** The checks cover the tax ID digits, the birth date, the email shape and a balance over 10 times the one already loaded. Phone and name are not checked, and a row with nothing loaded before it, or a zero balance, has no jump check.
- **The merge rules are written in one SQL statement.** Rows join when birth date, tax ID digits and the name after the first space match. The core system wins on name, the newest filled email and phone win, and balances add up. A changed surname is not matched.
- **A released row is checked again.** The corrected value goes through the field checks, but a balance is taken as confirmed. If a newer change for that row was already taken, the old row is not written over it.

![A balance jump held for the owning team to confirm](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-record-sync/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Core change log] --> S[Staging]
  B[Bank change log] --> S
  S --> V[Row checks]
  V -->|fails| Q[Quarantine]
  V -->|passes| R[(Source records)]
  R --> G[(Trusted records)]
  Q -->|released| R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | SQLite in memory |
| Pipeline | A JSON definition in the shape of an Azure Data Factory pipeline, read by this project's own runner |
| Page | One static HTML file with its script inside |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/member-record-sync
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn member_sync.api:app --port 8080
```

Open http://localhost:8080 in a browser. The pipeline definition is served at `/api/pipeline`.

## Technical details

- **Runner:** it applies each activity's dependencies, and retries a simulated bank timeout as often as the activity allows, without waiting. Azure is not used.
- **Change capture:** one change log for both sources holds insert, update and delete rows.
- **State:** one shared copy in memory for all visitors, gone at restart. There is no sign in.
- **Input:** a corrected balance is not checked for a sensible range, so a value such as infinity can break the page until the data is reset.
- **Tuning data:** 120,000 generated transactions. The times are from this server and vary between runs.
- **Tests:** first load, repeat run, updates and deletes, retry, restart after failure, release of a held row and use of the index.
- **Not included:** scheduling, streaming or a connection to a real banking system.
