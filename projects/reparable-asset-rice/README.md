# Repairable Asset Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reparable-asset-rice-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Oracle PL/SQL](https://img.shields.io/badge/Oracle-PL%2FSQL-C74634)](https://docs.oracle.com/en/database/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Aircraft parts that can be repaired go out to repair vendors and have to come back. Someone must know
where each part is, whether a vendor's message can be trusted, and which parts are late. This desk
loads an old parts file, checks each vendor message and lists the late parts.

**Live demo: [reparable-asset-rice-demo.tanglement.dev](https://reparable-asset-rice-demo.tanglement.dev)**

The parts, vendors and dates are invented.

![Old parts file loaded, four rejected rows with reasons, and two late parts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reparable-asset-rice/docs/main.webp)

## Try it

Each visitor gets a fresh copy of the data.

1. Look at **1. Conversion**: 5 rows are loaded and 4 rejected, each with its reason. Under **2. Report**, two parts are late, one of them by 82 days.
2. Press **Good update**. The answer is APPLIED. Press **Same message again**, and the answer is DUPLICATE.
3. Press **Skips a step**, **Older than current**, **Unknown serial** and **Bad date**. Each one is refused with its own code.
4. Press **Close out a part**. It is applied, and the audit trail under **4. Assets and audit trail** lists only the two changes that went through.
5. Press **Trigger: extension** under **5. The PL/SQL** to read the Oracle version of the rule that refused the skipped step.

## What it does

| Part | What it does |
|---|---|
| Conversion | Loads the old file, cleans serial numbers, and keeps rejected rows with a reason |
| Report | Parts out for longer than the vendor's contract allows, most days late first |
| Interface | Reads one vendor message per line and answers with a result code |
| Extension | A trigger that allows only listed status changes and writes the audit trail |
| Assets and audit trail | Current status of each part, and the changes that were applied |
| The PL/SQL | The source of the package, the trigger and the tables |

## Why it is built this way

- **The status rule sits in the database.** A trigger refuses a change that is not in the table of allowed moves, so a hand-written `UPDATE` is refused too. Limit: it guards status updates. A new row can be inserted with a finished status, and whoever may edit the table of moves can change the rule.
- **A rejected row keeps its reason.** The conversion puts it in an error table, so loaded plus rejected equals the rows read. Limit: a row gets one reason, the first that applies. Running the conversion again also clears the audit trail and the applied updates.
- **A repeated message is applied once.** The interface looks up the message number in its log. Limit: it compares the number alone. A second part sent under a used number is answered DUPLICATE and skipped.
- **Two updates for one part wait for each other.** The package locks the part's row, so the second update sees the result of the first. Limit: the lock covers one part. Two sessions that send one message number for two parts at the same moment can both be applied.
- **The page runs a copy that is tested against Oracle.** The page uses SQLite, so it runs without Oracle. The same scenario runs on both, and the results must match. Limit: the match is proven for that scenario of ten messages, not for other input.

![Answers to the vendor messages, with refused ones by code and the audit trail below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reparable-asset-rice/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  O[Old parts file] --> C[Conversion]
  C --> E[Rejected rows]
  C --> P[(Assets)]
  V[Vendor message] --> I[Interface]
  I --> T{Trigger: allowed move?}
  T -->|yes| P
  T -->|yes| U[Audit trail]
  I --> L[Feed log with result]
  P --> R[Report of late parts]
  R --> A[FastAPI app and page]
```

The page runs these steps in SQLite. The files in `db/` hold the same steps in PL/SQL.

## Stack

| Layer | Choice |
|---|---|
| Database code | Oracle PL/SQL: one package, one trigger, tables and indexes |
| Page data | SQLite in memory, built from the same schema and seed scripts |
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Tests | pytest, with Oracle Database Free 23 in CI |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/reparable-asset-rice
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn rar.api:app --port 8080   # then open http://localhost:8080
```

Without an Oracle database, `pytest` skips the Oracle test. To run it, set `RAR_ORACLE_USER`,
`RAR_ORACLE_PASSWORD` and `RAR_ORACLE_DSN`. Use an empty schema, because the test drops its tables.

## Technical details

- **Privacy:** there are no accounts. A visitor's copy lives in memory, and the server keeps the latest 100 copies. An older one ends with a note to reload the page.
- **Limits:** a message has at most 200 characters. The report date is fixed at 30 June 2026. A message dated in the future is accepted.
- **Data:** nine old rows, three vendors with 30, 45 and 60 days of contracted turnaround, and six allowed status changes.
- **Tests:** vendor messages with their expected codes, on SQLite and on Oracle, plus the web API and the separation of visitors.
- **Not included:** sign-in, saved data, and a real vendor connection.
