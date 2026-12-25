# Release Gate for a Database Web API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-api-regression-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![PostgREST](https://img.shields.io/badge/PostgREST-API-555555)

Some web APIs are built straight from a database, so a small database change can slow them down,
show one customer another customer's data or break an app that uses them. This app tries a change on
a real database, replays requests before and after, and blocks it when its rules find a leak, a failure or a large slowdown.

**Live demo: [data-api-regression-gate.demo.tanglement.ai](https://data-api-regression-gate.demo.tanglement.ai)**

All organisations and support tickets are invented.

![A blocked change with each request before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-api-regression-gate/docs/main.webp)

## Try it

1. Press **Recreate the report view with a new column**, then **Run the gate**. It is blocked for access: the report now returns other organisations' tickets.
2. Press **Explain and fix**. When a model answers, you see its proposal, plus a fix written by hand if the proposal did not pass. When the gateway cannot be reached, you see the hand-written fix.
3. Press **Drop an index that looks redundant**, then **Run the gate**. It is blocked for speed, with times before and after and the query plan.
4. Press **Rewrite the ticket row policy**, **Run the gate**, then **Explain and fix**. The model may hand back the slow expression; the replay then rejects it.
5. Press **Add a nullable assignee column**, then **Run the gate**. It is safe to ship.

## What it does

| Part | What it does |
|---|---|
| Pick a change | Five prepared database changes, with their SQL |
| Verdict | Each request before and after, with status and findings, plus rows and times for successful ones |
| Ask the model for a fix | A proposed statement, replayed if the filter allows it, with a draft update |
| Gate accuracy on labelled changes | The verdicts on all five changes, run at start-up |

## How the AI is kept honest

- **The verdict comes from measured requests.** Plain rules compare status, fields, rows and times; the model takes no part. The limit: speed findings depend on timing on a small shared host.
- **A proposed fix counts after a replay.** The statement is applied and the requests run again. The limit: the replay is seven read requests, so it says nothing about writes or load.
- **Model SQL is filtered before it runs.** It must begin like an index, view, policy or column rename statement and avoid some words and comment marks. It runs as the schema owner, not a superuser. The limit: this is pattern matching, not a parser.
- **The app tries to restore the schema after each run.** It runs the change's undo SQL, and rebuilds if that fails or a comparison finds a difference. The limit: the comparison does not read view queries or column defaults.
- **The access check is narrow.** It spots another organisation's rows in responses that carry the organisation id, which the report request does, and a refused caller who can now read rows. Other leaks can slip through.

![A model fix rejected by the replay, with the rule-based fix below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-api-regression-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[Gate]
  G -->|replayed requests| R[PostgREST] --> P[(PostgreSQL)]
  G -->|psql| P
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one static HTML page |
| Database | PostgreSQL 17 with row level security |
| API under test | PostgREST with signed JWT tokens |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Packaging | Docker |
| Tests | pytest |

## Run it

Needs Docker for the app. The tests need Python 3.11 or newer.

```bash
cd projects/data-api-regression-gate
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
docker build -t data-api-gate .
docker run --rm -p 8080:8080 data-api-gate
# in a second terminal
cd projects/data-api-regression-gate
docker run --rm data-api-gate python -m apigate.evaluate
```

To get model proposals, pass `LLM_GATEWAY_URL` to the container.

## Technical details

- **Speed rule:** a finding when the median at least doubles, or the 99th percentile doubles with the median up by half. The figure that doubled must rise by 2 ms or more.
- **Measurement:** 100 timed requests after 15 warm-ups for a request that succeeds, one client. A failing request stops early. It shows the size of a slowdown; it is not a load test.
- **Data:** 20 organisations and 90,000 tickets, generated at start. The database lives in a temporary directory and is not kept.
- **Runs:** one replay at a time, on one shared database.
- **Model:** the request sends the schema outline, the change, the findings (speed ones as one fixed sentence) and some repair patterns, plus the visitor's forwarded address. It sends no API key and no model name. A reply whose content is null makes the request fail.
- **Tests:** `pytest` checks the rules and the SQL filter. The end-to-end test is skipped on a machine without PostgreSQL and PostgREST.
- **Not covered:** writes, database functions called through the API, embedded resources, concurrent load and migration locks.
