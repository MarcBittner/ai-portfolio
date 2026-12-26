# First move out of the old app

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://old-app-first-move-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company replaces its old Rails app piece by piece. Move the wrong piece first, and a letter can be issued
while the visit it belongs to never hears of it. For the engineering lead who decides the order, this page reads a log of the old app, shows which tables must move together,
and plans the steps before the contractors leave.

**Live demo: [old-app-first-move-planner-demo.tanglement.dev](https://old-app-first-move-planner-demo.tanglement.dev)**

The app, its log and the open tickets are invented.

![A proposed move that would tear transactions apart, above a map of endpoints and tables](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-app-first-move-planner/docs/screenshot.png)

## Try it

1. Read the top box. The team wants to move booking first. That would tear 137 transactions apart, because 10 tables hang together. Press the button that starts with **Untie the harmless writes**.
2. The single block falls into 6 coloured groups. One tie is left. Press **See the decision that is left**. Issuing a letter also marks the visit. Press the button that starts with **Let**.
3. The plan is worked out again. Go back up. The payment webhook still changes the same tables, so press the button that starts with **Take**. The answer is now yes, and 45 of 55 open tickets leave the old app in time.
4. Press the button that starts with **Write the work order**. You get each transaction to keep, each event to send, and which endpoints a coding agent may draft.
5. Set **Contract ends after week** to 8. Letters now come first, because the contractors can still hand them over. The other steps turn grey: the in-house team would build them alone.

## What it does

| Part | What it does |
|---|---|
| What changes together | A map of endpoints and tables, one colour for each group that needs one owner |
| What ties the groups together | Harmless writes with the evidence, and the single writes that are yours to decide |
| The order that frees most tickets | Steps by week, with the hours, the hand-over and the contract end |
| The work order | One step as text for a contractor, an engineer or a coding agent |
| What the plan counts on | Hours, dates, guarded tables and tickets, open to change |
| Use your own Rails log | Reads a file or pasted lines in the browser |

## Why it is built this way

- **The log decides what belongs together.** It reads each request with its SQL lines. Tables changed in one committed transaction join a group. The limit: code that did not run while the log was written does not show.
- **Harmless is a rule with evidence.** A table is history if at least half of the writing endpoints, and three or more, only add rows, and none changes them or reads them back in the same request. A column is derived if its name says so, such as `documents_count` or `last_seen_at`. The limit: names can mislead, so you can tie each one again.
- **Money and states are left to a person.** For a tie that splits a group, the page shows how often it happens and what goes stale. The limit: it offers single writes, not combinations.
- **Contractors build only what they can hand over.** A step that would end too late goes to the in-house team or is not started. The limit: hours come from simple rates that you set.
- **Guarded data stays with people.** A coding agent gets endpoints that only read, or change one table, and touch no guarded table. The limit: you say which tables are guarded.

![The plan after one decision, with the steps before and after the contract ends](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-app-first-move-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Log of the old app] --> R[log.ts: requests and transactions]
  R --> K[knots.ts: groups, ties, conflicts]
  K --> P[plan.ts: hours, order, hand-over]
  P --> W[work.ts: work order]
  K --> U[React page]
  P --> U
  F[FastAPI] -->|page only| U
```

## Stack

| Layer | Choice |
|---|---|
| Reading and planning | TypeScript, in the browser |
| Page | React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn: the built page and `/health` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/old-app-first-move-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn firstmove.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a log holds personal data, so it stays in the browser. The page has no code that sends it, and is served with `connect-src 'none'`, which blocks fetch and similar calls. The tab keeps names and counts until you close it.
- **Log format:** Rails with SQL lines, PostgreSQL or MySQL quoting, request tags, Sidekiq or Active Job lines. Files up to 60 MB.
- **Order:** up to 7 groups, the search covers all orders. With more, each next step is the one with the most tickets for a week of work.
- **Tests:** groups, conflicts, hours and weeks worked out by hand.
- **Not included:** writing the new service, checking both apps against each other, sign-in, an AI model.
