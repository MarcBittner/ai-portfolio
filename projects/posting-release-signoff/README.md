# Posting Release Sign-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://posting-release-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)

A banking platform updates the service that posts deposits. Halfway through, a server dies, old and new versions run side by side, and a member's $250 lands twice.
This tool runs the release's own SQL through hundreds of such orders before it ships. It says sign off or hold, shows the shortest way to break the release, and looks for a repair.

**Live demo: [posting-release-signoff-demo.tanglement.dev](https://posting-release-signoff-demo.tanglement.dev)**

All institutions, accounts and releases are invented.

![The hold verdict, the grid of old and new versions, and the failing order step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/posting-release-signoff/docs/screenshot.png)

## Try it

1. **Round 1: as submitted** is open and on **Hold**. The table on the right replays one deposit until account 20417 shows $1,500.00 instead of $1,250.00.
2. Under **What must be true**, press **One institution's deposits never change another's**. A second institution's deposit has the same number and vanishes.
3. Open **Round 2: after review** and press **Sign off rolling deploy**. The server refuses: 56 orders still post a deposit twice. Press **Look at that plan**: **Drain and switch** holds. Set **Deposits arriving a minute** to 1400 and the pause becomes too long, so it is on hold too.
4. Select **Rolling deploy** and press **Find a repair**. Read the changed lines, then press **Use this repair**.
5. Press **Sign off rolling deploy** again. All orders pass, and **Download sign-off record** gives you the record for that exact file.

## What it does

| Part | What it does |
|---|---|
| Verdict | Ready or Hold for the chosen plan, with the first broken rule |
| Rolling deploy, Drain and switch | Two ways to ship, each judged for the rollout and for the rollback |
| What the pause costs | Deposits waiting and minutes until the queue is back to normal |
| Where it breaks | Which pair of versions saw the deposit, and how many orders fail |
| The shortest way to break it | Each statement, with ledger entries, balance and announcements after it |
| The release file | The SQL itself. Edit it or paste your own, then press **Run the drill** |

**Column rename** is a third release. It breaks other teams' reports, and the built-in rules admit they have no repair for it.

## How the AI is kept honest

- **The database decides, not the model.** Each order runs the real migration, handlers and rollback in a new SQLite database. The verdict is read from the rows left behind.
- **A model's repair must pass every order.** It gets the file and the failures. One failing order and its answer is thrown out, and the page says why.
- **It cannot win by cutting the feature.** A model may change only the migration, the new handler and the rollback. A repair that stops writing a table or drops `PUBLISH` is rejected.
- **It works without a model.** Built-in rules try four known edits and keep the smallest set that passes. The page names who wrote the repair.
- **Isolation is measured.** Each institution must end exactly as it does when it is alone on the platform.

![A repair as changed lines, with its source and the reason for each edit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/posting-release-signoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> P[Release file parser] --> E[Drill engine]
  E -->|one new database per order| S[(SQLite in memory)]
  A --> R[Repair]
  R -->|proposal| M[Language model, optional]
  R -->|every candidate| E
  C[Command line gate] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Engine and API | Python 3.11, FastAPI, SQLite |
| Page | TypeScript, React 18, Vite |
| Model | Any OpenAI-compatible address, called with httpx |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/posting-release-signoff
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
pytest -q
python -m uvicorn postdrill.main:app --port 8080
```

As a pipeline gate, this exits with 1 while the release is on hold:

```bash
python -m postdrill src/postdrill/samples/2-after-review.sql --plan rolling
```

## Technical details

- **Faults:** a crash after each statement, a late resend, and an instance that hangs outside a transaction and wakes up later. Each order has one such fault. Some orders then roll back and send the deposit once more.
- **Limits:** SQLite stands in for the production database, so lock times, load and isolation levels are not tested. A pass covers these orders and three sample deposits, not every possible one.
- **Sign-off:** the server runs the drill again before it signs. The record holds the file's SHA-256. The command line gate checks the orders, not the pause.
- **Model:** set `LLM_GATEWAY_URL`, and `LLM_MODEL` if the address needs one. At most 40 calls an hour.
- **Your own rules:** add `-- @check` and one SELECT that returns a row for each violation.
- **Privacy:** nothing pasted is stored. With a model connected, **Find a repair** sends it the file.
- **Pasted SQL:** runs in memory with limits on size, work and time. Attached databases and extensions are blocked.
- **Tests:** expected results were worked out by hand from the SQL. They cover crashes, rollback, isolation, wrong input, parallel visitors, and a model that fails or is wrong.
- **Not included:** sign-in, stored history, a connection to a real deployment.
