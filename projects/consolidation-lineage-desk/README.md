# Consolidation lineage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://consolidation-lineage-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A finance team reports one profit and loss for three companies that keep their books in dollars,
pounds and euros. This desk shows the transactions behind each amount, and lets new accounting
data in only when the updated totals pass their checks.

**Live demo: [consolidation-lineage-desk-demo.tanglement.dev](https://consolidation-lineage-desk-demo.tanglement.dev)**

All companies, figures and exchange rates are invented.

![Group profit and loss, with the transactions behind one amount](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consolidation-lineage-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Profit and loss, US dollars** shows September to November for the whole group.
2. Select the **Software** amount for Nov. Six transactions appear below, each with its exchange rate, and their total matches the report.
3. Leave **Update method** on **Coding agent draft (planted bug)** and press **Sync November changes**. The update is rejected, three wrong totals are named, and the report stays as it was.
4. Set **Update method** to **Reviewed update** and press **Sync November changes**. It is published, and six changed amounts are highlighted.
5. Set **Books** to **Harbor UK (GBP)** to see one company alone, with the fee it pays the US company.

## What it does

| Part | What it does |
|---|---|
| Profit and loss | The group or one company, in US dollars, for three months |
| Behind an amount | Source id, company, date, booked amount, rate and US dollars for each transaction |
| New data from the accounting system | Five waiting changes: two new, one amended, one moved, one deleted |
| Checks | Three checks with pass or fail, and the totals that are wrong |
| Sync history | The last five attempts, published or rejected |

## Why it is built this way

- **A miscalculated update does not reach the report.** New data and new totals go into one database transaction, and a failed check rolls it back. The checks compare totals with transactions: a wrong amount sent by the accounting system is still published.
- **The quick update is tested against a slow one.** The update touches only the totals that changed. A full rebuild in separate Python code must then agree to the cent. Both read the same rate table, so a rate that was wrong from the start goes through.
- **An amount equals the lines behind it.** Each transaction is converted and rounded once, at the rate of its month. Gross and operating profit are sums of such amounts and cannot be opened.
- **A change to a signed-off month's total is refused.** September and October are signed off, and a one dollar change to October was rejected. Only the month's total is guarded: moving a cost between two lines of that month passes.

![A rejected update that names three wrong totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consolidation-lineage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> P[(PostgreSQL)]
  A --> U[Update method]
  U -->|one transaction| P
  P --> C[Rebuild and checks]
  C -->|all pass| K[Commit]
  C -->|one fails| X[Roll back]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, built with Vite |
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | PostgreSQL through psycopg, money as `numeric` and `Decimal` |
| Tests | pytest against a real database, and Vitest |

## Run it

Needs Python 3.11 or newer, Node 22 and an empty PostgreSQL database. The tests and the start command drop and rebuild their tables there.

```bash
cd projects/consolidation-lineage-desk
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
python -m pytest
python -m conslineage   # http://localhost:8080
```

The `Dockerfile` builds one image that brings its own PostgreSQL.

## Technical details

- **No model is called.** The draft update was written by hand to show a plausible mistake: it ignores deleted transactions and leaves the old line alone when one is moved.
- **Fees between the companies:** they are left out of the group report and shown in a note below it. A check makes sure they cancel out.
- **Speed:** the update is small, but the rebuild reads the full transaction table at each sync, so the check gets slower as data grows.
- **Double presses:** the waiting changes are locked during a sync. Of six syncs sent together, one was published and the others were told that the changes are already in.
- **Privacy:** there is no sign-in. Visitors share one copy of the data, and a restart resets it.
- **Tests:** amounts against their transactions, the rejected draft, the published update against a rebuild, and refused input.
- **Not included:** a live accounting connection, a balance sheet, cash flow, and currency translation adjustments.
