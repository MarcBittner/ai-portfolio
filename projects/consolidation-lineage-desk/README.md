# consolidation-lineage-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://consolidation-lineage-desk-demo.tanglement.dev

![group profit and loss with a rejected update](docs/screenshot.png)

A finance team reports one profit and loss for three companies that keep their books in dollars, pounds and euros. Every number must trace back to real transactions, and new data from the accounting system must not quietly break a total. This demo shows both: select any amount to see what is behind it, and send in new data through an update that is published only if it passes the checks. All companies, figures and exchange rates are invented.

## Try it

1. Press **Reset sample data**. Under **Profit and loss, US dollars** you see September to November for the whole group.
2. Select the **Software** amount for Nov. **Behind Software, Nov** lists the transactions, the exchange rate used on each, and a total that matches the report.
3. Leave **Update method** on **Coding agent draft (planted bug)** and press **Sync November changes**. The update is rejected, three wrong totals are named and the report does not change.
4. Set **Update method** to **Reviewed update** and press **Sync November changes**. It is published and the changed amounts are highlighted.
5. Set **Books** to **Harbor UK (GBP)** to see one company on its own, including the fee it pays the US company.

## Why it is built this way

- Updates only touch the totals that changed, because rebuilding everything gets slow as data grows. A full rebuild written separately, in different code, is the test that the shortcut is right.
- The new data and the new totals are written in one database transaction. A failed check rolls all of it back, so readers never see a half-applied update.
- Each transaction is converted and rounded once, at its month's rate. A cell is then exactly the sum of the lines behind it.
- The checks are fixed rules on data, not a model's opinion. That makes them usable as acceptance criteria for code written by a coding agent.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL. Money is `numeric` in the database and `Decimal` in Python.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL (every cell ties to its transactions, the draft update is rejected with nothing changed, the reviewed update equals a rebuild) and Vitest for formatting, both run in CI.
- No model is called. The draft update is written by hand to stand for a plausible mistake: it ignores deleted transactions and lines moved to another account.
- Not included: sign-in, a live accounting connection, balance sheet or cash flow, currency translation adjustments.

```sh
docker build -t consolidation-lineage-desk . && docker run -p 8080:8080 consolidation-lineage-desk
```
