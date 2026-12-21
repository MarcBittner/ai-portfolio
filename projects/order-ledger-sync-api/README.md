# order-ledger-sync-api

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small backend service written the way a team would want to maintain it: a REST API takes orders, posts them to a double-entry ledger in a database, and pushes each one to a downstream system that sometimes fails. Short modules, typed request models, integer cents, tests for every rule, and an OpenAPI page at `/docs`.

Synthetic data: invented orders and a stand-in downstream system.

## Try this (about 3 minutes)

1. **Send an order.** Press *POST /api/orders*. The response shows status `posted`, the tax split and one attempt. The ledger gets three lines (receivable, revenue, sales tax payable) and debits equal credits.
2. **Send it again.** Press the same button with the same key: HTTP 200, `replayed: true`, and the ledger does not change. Press *Same key, changed amount*: HTTP 409, because a key may not carry a different payload.
3. **Break the downstream.** Press *Fail next 2 calls*, change the key and order id, send: the service retries and posts on the third attempt (the log shows each failure). Press *Fail everything* and send another: after four attempts the order is `failed` and has no ledger lines. Press *Heal the ERP* then *Post failed orders*: it is posted.
4. **Reconcile.** Press *Corrupt a ledger line* for an order, then *Find drift*: the mismatch is listed with expected and found amounts, and the books are out of balance. Press *Repair*, then *Find drift* again: clean.
5. **Run the checks.** Eight named invariants run on the server and show PASS or FAIL. The unit tests run the same functions.

## Why it is built this way

- **Idempotency in the database, not in the client.** The key and a hash of the payload are stored with the response, so a network retry cannot double-post and a reused key with new data is refused.
- **Bounded retry.** Four attempts per order, then a visible `failed` state that can be posted later. No hidden queue and no sleep in the code path, so tests are instant.
- **Money is integers.** Tax is computed in basis points with half-up rounding; a check pins the rounding.
- **Reconciliation is a query.** Each posted order must have exactly its three ledger lines; anything else is reported and can be repaired.
- **One rule, one place.** `ledger.py` holds the rules, `api.py` only translates HTTP, `selfcheck.py` names the invariants that both the page and pytest use.

What it does not do: it keeps data in memory and resets on restart, it has no authentication, and the downstream is a stub.

## Run locally

```bash
cd projects/order-ledger-sync-api
./run.sh setup
./run.sh serve   # http://127.0.0.1:8091
./run.sh test
```

## Technical details

Python 3.11, FastAPI, pydantic v2, SQLite (in memory, one connection behind a lock). `POST /api/orders` requires an `Idempotency-Key` header and returns 201 for a new post, 200 for a replay, 409 for key reuse with a different payload and 422 for a bad body. Other routes: `GET /api/state`, `POST /api/erp/fail`, `POST /api/retry-failed`, `POST /api/tamper/{order_id}`, `POST /api/reconcile?repair=`, `POST /api/reset`, `GET /api/checks`, `GET /health`. Tests: `tests/test_all.py` (invariants plus HTTP behaviour). Deployed as a 128 MB container listening on `$PORT`.
