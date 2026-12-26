# NAV check rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://nav-check-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

An engineer sets up a daily price check for a client's investment funds. If the check is
too loose, a wrong fund price goes out. If it is too tight, people drown in false alarms. This app
replays the check on the client's own past before it goes live, and lists what the client still has to decide.

**Live demo: [nav-check-rehearsal-demo.tanglement.dev](https://nav-check-rehearsal-demo.tanglement.dev)**

The funds, prices and errors are invented.

![The client's text, the verdict and the grid of funds by day](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nav-check-rehearsal/docs/screenshot.png)

## Try it

1. Read the red box. The check, drafted from the client's text, misses 3 of 7 known errors, lets 4 fund-days pass without a test and raises 6 false alarms.
2. Press **See the first day it let through**. A fund had no benchmark that day. In SQL an empty difference is not greater than the tolerance, so the fund passed.
3. Press **Try all changes this history supports**. Missed errors fall to 0 and false alarms to 2. The box stays red, because the client has not agreed.
4. Under "What the client has to agree to", press **Client declines** on the last line. The setting leaves the check and the error it would have stopped is kept as an accepted gap.
5. Press **Record the client's yes to all**, then **Open the switch-on files**.

## What it does

| Part | What it does |
|---|---|
| What the client asked for | The client's text, and a button that drafts the check from it |
| Every fund, every day | Each fund-day marked as missed, stopped, false alarm or not tested. Press one to see the sum |
| Changes this history supports | Settings measured in turn, and what no setting solves |
| What the client has to agree to | Settings the client's text does not contain, with what happens without them |
| The check | The YAML, open to edit, and the SQL it runs |
| The client's files | Four CSV files to edit, paste or load |

## How the AI is kept honest

- **A model may draft the check, and each value needs its quote.** A number must stand in the client's text next to the group it is for. If one value fails, the whole draft is thrown away and fixed reading rules take over. The limit: the quote test uses the same rules, so unusual wording is refused.
- **The page says who drafted the check.** It names the model, or says "Drafted by rules, no model" and why. The limit: the live demo may run without one.
- **What the text leaves out stays out.** The draft adds no setting the client did not write, and lists each silent point. The limit: the rules read plain English with "bps", "basis points" or "%". A sentence such as "do not flag" or "all except" is listed, not guessed at.
- **No model decides whether the check is ready.** Code counts the replay and compares the settings with the first draft. The server repeats this before it hands over the files. The limit: draft and answers come from the browser, without a sign-in, so whoever presses the button speaks for the client.

![After the guided path: what the client agreed to, the gap it accepted, and the switch-on files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nav-check-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> D[draft.py: text to check]
  D -. optional .-> M[Model gateway]
  A --> S[sqlgen.py: check to SQL]
  S --> R[(DuckDB in memory)]
  R --> P[plan.py: changes to try]
  R --> G[gate.py: verdict]
  G --> F[pack.py: switch-on files]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Replay | DuckDB, one in-memory database per request |
| Files handed over | YAML, SQL, a Databricks bundle, JSON evidence |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/nav-check-rehearsal
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn navcheck.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps no file and no text. The browser tab holds your work. With a gateway set, the client's text and the asset class names go to it, with the visitor's address as an id.
- **Own data:** up to 2,500 fund-days and 40 asset classes. A bad row is refused with its line number.
- **SQL:** a visitor cannot send SQL. The check is a closed list of settings, and names with quotes are refused.
- **Databricks:** the SQL gave the same rows in a local Spark 3.5 as in DuckDB (`tests/spark_parity.py`, run by hand). The bundle has not been deployed to a workspace. It has no schedule and expects four tables.
- **Small samples:** a tolerance can rest on one known error. The page shows the days and errors behind it.
- **Unlogged errors:** a false alarm may be an error that nobody logged.
- **Not included:** sign-in, other checks, holiday calendars and sending to the client.
