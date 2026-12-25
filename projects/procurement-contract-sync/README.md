# Procurement to contract sync

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://procurement-contract-sync.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A company signs a contract with a supplier, then buys against it from several systems. This app
reads each purchase order, checks it against the contract, and posts it to the accounting system
(ERP). An order that fails a check waits for a person.

**Live demo: [procurement-contract-sync.demo.tanglement.ai](https://procurement-contract-sync.demo.tanglement.ai)**

All companies, contracts and orders are invented, and the ERP is a stand-in.

![A posted order with its audit trail and contract spending](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/procurement-contract-sync/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Send order**. The outcome reads "Posted", and the order draws on two contracts.
2. Press **Send order** again. It reads "Duplicate", and the count of ERP documents does not change.
3. In **Message** choose **Payment terms differ from the contract** and press **Send order**. The order is held with the reason. Press **Post with the contract's terms**.
4. Choose **Same supplier under its ERP number**, set **ERP behaviour** to **ERP is down** and send. Three attempts fail and the order waits. Press **Retry ERP post**.
5. Press the button "Try to open Juniper Labs's order". The request uses your customer's key and answers 404.

## What it does

| Part | What it does |
|---|---|
| Incoming purchase order | Four sample messages per customer, editable, and four ERP behaviours |
| Orders | Status, ERP document number, lines and the steps each order went through |
| Contracts | Committed amount against each limit, payment terms and the orders that draw on it |
| Suppliers | One record for each supplier, with the system numbers seen so far |
| Customer separation | Asks for the other customer's order and shows the answer |

## Why it is built this way

- **Sources are translated into one order shape.** A connector is a table of field paths, and a customer can override entries. Limit: a source whose values need reshaping needs code.
- **Resending the same revision posts nothing new.** Sending the same message again is reported as a duplicate. Limit: a new revision of a posted order that passes the checks makes a second ERP document, and the first is not cancelled.
- **The order is saved before the ERP is called.** After an outage, the retry button runs only the ERP step again.
- **The database separates customers.** Row-level security covers the order, contract, supplier and ERP tables. Limit: the table of customers and keys has none, and the demo keys are public.

![A held order with its reason and the approval button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/procurement-contract-sync/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[P2P or ERP message] --> C[Connector: field table]
  C --> O[One order shape]
  O --> K[Checks against contracts]
  K --> D[(PostgreSQL)]
  D -->|problem| H[Held for a person]
  D -->|clean| E[ERP stand-in]
  H -->|approved| E
  W[React page] --> A[FastAPI]
  A --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Data | PostgreSQL through psycopg, with row-level security |
| Page | React 18 and TypeScript, built with Vite |
| Tests | pytest against a real PostgreSQL, and Vitest for screen helpers |

## Run it

Needs Python 3.11 or later, Node 22, and an empty PostgreSQL database with a superuser login.

```bash
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m procsync
```

Then open http://localhost:8080. The tests and the start both drop and recreate the tables.

## Technical details

- **Checks:** unknown supplier, unknown contract, another supplier's contract, lapsed contract, currency, payment terms and the contract limit. Only payment terms and the limit can be approved.
- **Limit check:** it runs when an order arrives, not again on approval. Orders held earlier can together pass the limit once approved.
- **Retries:** three attempts with a short backoff. The ERP write is keyed by source, order number and revision, so a lost reply finds the first document.
- **Old revisions:** a lower revision does not replace the stored one. A change to a field the connector reads, sent under the same revision, is refused.
- **Privacy:** there is no sign-in. Visitors share the data, and **Reset sample data** resets it for both customers.
- **API:** REST, described at `/docs`. Design notes are in `docs/adr/`.
- **Not included:** real procurement or ERP connections, a background retry queue and schema migrations.
