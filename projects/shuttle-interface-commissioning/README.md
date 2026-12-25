# Shuttle interface commissioning desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shuttle-interface-commissioning.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An automated pallet warehouse cannot open until the business system, warehouse
software and shuttle controller agree on every pallet. This app runs sample
acceptance tests, traces each failure to a broken link and applies the fix.

**Live demo: [shuttle-interface-commissioning.demo.tanglement.ai](https://shuttle-interface-commissioning.demo.tanglement.ai)**

The site, the pallets and the systems are invented and simulated.

![Acceptance tests with failures and the go-live status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shuttle-interface-commissioning/docs/main.webp)

## Try it

1. Press **Reset commissioning**, then **Run acceptance tests**. Two tests pass, five fail and go-live is blocked.
2. Press **Open trace** beside UAT-01. You see the messages and that 2,600 lb was read as 2,600 kg.
3. Press the Apply button for CR-101. The earlier results now say re-test.
4. Press **Run acceptance tests** again. UAT-01 passes. Open each remaining failure and apply its change, then run once more until go-live is ready.

## What it does

| Part of the page | What it does |
|---|---|
| Acceptance tests | Seven tests in three stages, with pass, fail, re-test or not run |
| Message trace | The messages between systems for one test, with the faulty step marked |
| Change requests | Four fixes, each shown as open or applied |
| Interface requirements document | A text table of the links, fields and current rules |

## Why it is built this way

- **A change sends the results back to re-test.** Each result is stored with a list of applied changes, and a different set later marks it re-test. Limit: a change applied while tests are running can be recorded wrongly.
- **Go-live needs a current pass on all tests.** A test that failed, was not run or needs a re-test keeps it blocked. Limit: ready means these seven sample tests pass.
- **A failure names the change that fixes it.** Each failed test shows its messages, marks the faulty steps and points to one change request. Limit: faults and fixes are written into the code.
- **A resent move can be harmless.** With CR-103 applied, a repeated telegram number runs no second move. Limit: it is modelled for the one test where an acknowledgement is lost.

![The message trace of a failed test and its change request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shuttle-interface-commissioning/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[One page] --> API[FastAPI]
  API --> S[Pallet move simulation]
  S --> E[ERP to WMS to WCS to PLC trace]
  API --> DB[(PostgreSQL)]
  API --> DOC[Interface requirements document]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Database | PostgreSQL through psycopg |
| Page | Static HTML, CSS and JavaScript |
| Tests | pytest |

## Run it

You need Python 3.11 or newer and a PostgreSQL database. Set its address first.

```bash
cd projects/shuttle-interface-commissioning
export DATABASE_URL=postgresql://user:password@localhost:5432/dbname
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn interface_desk.app:app --port 8080
```

Then open http://localhost:8080. The tests clear the two tables this app uses.

## Technical details

- **Simulation:** ERP, WMS, WCS and the PLC are simulated inside one program. No telegram goes over a network and no machine moves.
- **Data:** the database keeps applied changes and test results. The page has no login, so visitors share them; **Reset commissioning** clears them.
- **The tests:** two factory acceptance tests, three site tests and two user tests, each with a fixed slot and weight.
- **Lift time:** a move needs 1.5 seconds per level, and the controller software waits 5 seconds, or 15 with CR-104.
- **Automated tests:** they cover the simulation and, when a database address is set, the web API.
- **Not included:** a real controller or message broker.
