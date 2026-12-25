# ERP order cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://erp-order-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Orders from a storefront and an order system have to reach a business system (an ERP)
safely. This desk sends them through, breaks the delivery on purpose, and shows which
risks have been seen handled.

**Live demo: [erp-order-cutover-desk.demo.tanglement.ai](https://erp-order-cutover-desk.demo.tanglement.ai)**

All orders are invented, and the ERP and both source systems are simulated.

![The cutover desk with its test buttons and unproven gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-order-cutover-desk/docs/main.webp)

## Try it

1. Press **Reset desk**, then **Valid storefront order** and **Valid order-system order**. Both are mapped to one order shape and get an ERP reference.
2. Press **Payload missing a mapped field**. The reply names the missing paths.
3. Press **Forged signature**, **Same event delivered twice**, **ERP fails twice, then recovers** and **ERP down for the whole retry budget**.
4. Press **Replay dead letters (ERP is back)**. The parked order is delivered and the banner turns to **GO-LIVE: all gates passed**.
5. Press **GraphQL: orders { id status erpRef attempts }** to read the orders back.

## What it does

| Part of the page | What it shows |
|---|---|
| Send traffic and Break it | Buttons that send good, incomplete, forged, repeated or failing orders |
| NOT READY or GO-LIVE line | Whether the gates passed, above a table of five gates |
| Last response | What the page shows after the latest send, replay or reset |
| Read API | Orders through GraphQL or `/api/orders` |
| Event log | The latest 40 entries: synced, retried, rejected, duplicate and parked |

## Why it is built this way

- **The signature is checked before the body is read as JSON.** On the two webhooks, a wrong signature of the right form gets a 401 and creates no order. The limit: the shared secret is a constant in the code.
- **A repeat of a synced event is answered from memory.** The event id is the key. The limit: a parked event sent again can sync and is then sent again by replay, with the same ERP reference, and both source systems share one set of ids.
- **Retries are bounded, then the order is parked.** After three failed attempts it waits for a replay. The limit: there is no pause between attempts, and a restart clears the parked orders.
- **Go-live follows what was seen.** The gates are a mapped order, a rejected signature, a caught duplicate, a successful retry and a replayed parked order. The limit: a gate stays passed until a reset, and the missing-field case is not a gate.

![The desk after the replay, with each gate passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-order-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Signed webhook] --> A
  A --> D[Desk: verify, map, deliver]
  D --> E[Simulated ERP]
  D --> Q[Dead letters and log]
  A --> R[Order read routes]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One page held as a string in the Python code |
| Storage | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn cutdesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Webhooks:** `POST /webhooks/storefront` or `/webhooks/oms`, with an `X-Signature` header of `sha256=` plus the hex HMAC-SHA256 of the body, and an `event_id` in the body.
- **Mapping:** one table in `core.py` maps each system's fields to order id, customer, SKU, quantity and total.
- **Bad input:** a missing field is named. A quantity given as a word, or a body that is a JSON list, ends in a 500. A total given as the text nan is accepted and then breaks the order list.
- **GraphQL:** a small reader written in `gql.py` for `orders` and `order`.
- **Shared state:** visitors share one desk, and it resets on restart.
- **Tests:** mapping, signature, duplicate, missing field, retry, dead letter and replay, gates and GraphQL.
- **Not included:** a real ERP or storefront, sign-in, saved state or a language model.
