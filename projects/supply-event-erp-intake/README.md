# Supply Events into an ERP, Without Duplicates

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supply-event-erp-intake-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A hospital supply room reports what it uses and restocks, and the finance system (ERP) has to
record each change once. This app takes those events when they arrive twice, late, out of order
or half-filled, and when the ERP is down.

**Live demo: [supply-event-erp-intake-demo.tanglement.ai](https://supply-event-erp-intake-demo.tanglement.ai)**

All data is invented. The ERP is a stand-in built into the app.

![The dashboard with posted events and a trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supply-event-erp-intake/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Send event 1**, then **Send it again**. The event posts to the ERP, and the repeat is answered as a duplicate with no second ERP transaction.
2. Press **Same id, other quantity**. The answer is 409, because one id now carries two different payloads.
3. Press **Send seq 3 before seq 2**, then **Send seq 2**. The first one waits, then both post in order.
4. Press **Send incomplete event**, then **Fix the location**. The event is held with the missing field named, then posts.
5. Press **ERP down**, **Send event**, **ERP back** and **Run retry pass**. The waiting event posts on the retry.

Then press **Lose next ERP reply**, **Send event** and **Run retry pass**. Here the ERP saved the change but the sender never heard. Press an event row for its trace.

## What it does

| Part | What it does |
|---|---|
| Data contract | Checks each event's fields |
| Order | Uses the sender's sequence number for each item and room, and holds a later event until the earlier one posts |
| Post | Sends the event id to the ERP as the transaction key |
| Retry | An operator's retry pass resends failed events; after 5 failed attempts an event moves to dead letter for replay |
| Dashboard | Counts events by state, lists failure reasons and compares posted events with the ERP |
| Sign-in | Issues signed tokens with scopes to three demo services |

## Why it is built this way

- **The event id is the transaction key.** A repeat of a posted event with the same content adds no transaction, and a retry sends the same id. This relies on the ERP ignoring a key it has seen, which the stand-in does.
- **A lost reply is not a new event.** The sender cannot tell "not saved" from "saved, no answer", so a retry or a replay sends the same id again.
- **A held event can be corrected.** An event that fails on a field such as location is kept with its reason and can be sent again with the field filled in. The id itself cannot be changed this way.
- **Order is kept per item and room.** An event waits for the number before it. The limit: a dead-letter event blocks the later ones of that item and room.

![The trace of an event that needed a retry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supply-event-erp-intake/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Dashboard page] -->|token| A[FastAPI routes]
  A --> C[Data contract]
  C --> P[Pipeline: order, post, retry]
  P --> E[Simulated ERP]
  P --> D[Dashboard and traces]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page |
| Contract | Pydantic and a quantity check in code, with JSON Schema at `/contract` |
| Tokens | HS256, written with the standard library |
| Storage | In the server process, no database |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/supply-event-erp-intake
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn sei.api:app
```

Then open http://127.0.0.1:8000.

## Technical details

**Sign-in.** The demo client secrets are public on purpose and listed at `/auth/clients`, so anyone can get any role. The signing key is in the source. This stands in for a real identity provider. Tokens last 15 minutes.

**Scopes.** `events:write` sends and corrects events, `events:read` reads them and the dashboard, and `ops:admin` switches the ERP, retries, replays and resets.

**Data.** The page invents events for one supply item in one room. There is one shared state for all visitors, so another visitor's events can appear beside yours or use the same ids.

**Retries.** There is no timer. A failed event waits for **Run retry pass**. After 5 failed attempts it needs a replay call, which the page has no button for.

**Restart.** State is in memory and is lost when the server stops.

**Tests.** `tests/test_flow.py` covers duplicates, an id clash, out-of-order release, incomplete events, a reused sequence number, outage and lost-reply retries, dead letter and replay, traces, scopes, and a tampered or expired token.

**Not included.** No real ERP connector, no database, no message queue and no user accounts.
