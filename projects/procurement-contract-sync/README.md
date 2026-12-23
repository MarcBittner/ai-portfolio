# procurement-contract-sync

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://procurement-contract-sync-demo.tanglement.dev

![orders posted to the ERP and checked against contracts](docs/screenshot.png)

A company signs a contract with a supplier, then buys against it from several other systems. This demo takes each
purchase order from those systems, checks it against the signed contract, and sends it to the accounting system (ERP)
once and only once. An order that breaks the contract waits for a person. All companies and orders are invented.

## Try it

1. Press **Reset sample data**, then **Send order**. The outcome reads *Posted*, and the order appears under **Orders**
   with an ERP document number. It draws on two contracts at once.
2. Press **Send order** again. It reads *Duplicate* and the count of ERP documents does not change.
3. In **Message** pick *Payment terms differ from the contract* and press **Send order**. It is held, with the reason.
   Press **Post with the contract's terms**.
4. In **Message** pick *Same supplier under its ERP number*, set **ERP behaviour** to *ERP is down* and press
   **Send order**. Three attempts fail and the order waits. Press **Retry ERP post**.
5. Press **Try to open Juniper Labs's order**. The request is made with the other customer's key and answers 404.

## Why it is built this way

- Every source is translated into one order shape first. A new source, or a customer's own field names, is a table of
  field paths and not new code.
- A message is known by its source, order number and revision, and the ERP write carries the same key. A retry after a
  lost reply finds the first document instead of making a second.
- The order is saved before the ERP is called, so an outage loses nothing and only the last step runs again.
- The database itself hides one customer's rows from another, so a query that forgets to filter still returns nothing
  extra.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL and row-level security.
- React 18 and TypeScript, built with Vite.
- `connectors/` holds the common order shape and the field tables. `pipeline.py` receives, matches, checks and posts.
  Decisions are recorded in `docs/adr/`.
- Tests: pytest against a real PostgreSQL (duplicates, old revisions, retries, held orders, isolation), a contract test
  for every connector and customer, checks that connectors cannot reach the database and that every customer table has
  row security, and Vitest for the screen helpers. All run in CI.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart.
- Not included: real sourcing, procurement or ERP connections (the ERP here is a stand-in with switchable failures),
  sign-in (the two API keys are public), a background retry queue, schema migrations.

```sh
docker build -t procurement-contract-sync . && docker run -p 8080:8080 procurement-contract-sync
```
