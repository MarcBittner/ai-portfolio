# Orders into a ledger, safely retried

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-ledger-sync-api-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A finance team needs each order recorded once, even when a network retries or the system
downstream is down. This service takes orders, writes balanced ledger lines and shows what
failed.

**Live demo: [order-ledger-sync-api-demo.tanglement.ai](https://order-ledger-sync-api-demo.tanglement.ai)**

The orders are invented and the downstream system is a stand-in.

![An order posted with its ledger lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-ledger-sync-api/docs/main.webp)

## Try it

The demo's data is shared, so press **Reset** first.

1. Press **POST /api/orders**. The order posts and the ledger gets receivable, revenue and tax lines. Press it again: the stored answer comes back and the ledger does not change.
2. Press **Same key, changed amount**. It is refused with HTTP 409.
3. Press **Fail next 2 calls**, change the first two fields, and post. It succeeds on the third attempt. Press **Fail everything**, change them again and post: the order fails. Press **Heal the ERP**, then **Post failed orders**.
4. Press **Corrupt a ledger line**, then **Find drift** to see the mismatch. **Repair** puts it right.
5. Press **Run checks** to run the named checks on fresh data.

## What it does

| Part | What it does |
|---|---|
| Send an order | Posts an order under an idempotency key |
| Break the downstream | Makes the stand-in system fail a chosen number of calls |
| Reconcile | Compares each order with its ledger totals and can repair them |
| State | Orders, ledger lines, trial balance and recent log |
| Run the checks | Runs the same named checks the unit tests use |

## Why it is built this way

- **A repeated key does not post twice.** The key and a hash of the order are stored with the answer. Limit: the store is in memory, and a replay returns the first answer even if a failed order was posted later.
- **Retries have a fixed bound.** An order gets four attempts, then is marked failed with no ledger lines, ready to post later. Limit: there is no wait between attempts and no background queue.
- **Money is held in whole cents.** Tax is worked out in basis points and rounded half up. Limit: one tax rate, fixed in code.
- **Reconciliation compares totals.** For a posted order it checks the sum on each of its three accounts. Limit: lines on other accounts, or for unknown orders, are not noticed.

![Drift found by reconciliation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-ledger-sync-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI routes]
  A --> S[Ledger service] --> D[(SQLite in memory)]
  S -->|push with retry| E[Stand-in downstream]
  A --> C[Named checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Data | SQLite in memory, on one connection |
| Page | One static HTML page with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/order-ledger-sync-api
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
PYTHONPATH=src .venv/bin/uvicorn olsa.api:app --port 8091
```

## Technical details

- **API:** `POST /api/orders` needs an `Idempotency-Key` header. It answers 201 for a new order, 200 for a replay, 409 for a reused key with a changed amount, customer or order id, or for a repeated order id, and 422 when a field is missing or the amount is not above zero. The routes are listed at `/docs`.
- **Code:** `ledger.py` holds the rules, `api.py` translates HTTP and `selfcheck.py` names the checks.
- **Privacy:** there is no sign-in. Visitors of the demo see and change the same data.
- **Data:** a restart clears it.
- **Not included:** no real downstream system, no database on disk and no currency handling.
