# ERP load reconciliation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://erp-load-reconciliation-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)

A finance team cannot trust a revenue report that disagrees with its general ledger. This app
loads invoices from an ERP system and accounts from a CRM into a small warehouse, checks the
result, and publishes the report only when every month matches the ledger.

**Live demo: [erp-load-reconciliation-desk-demo.tanglement.dev](https://erp-load-reconciliation-desk-demo.tanglement.dev)**

All customers, invoices and amounts are invented.

![A blocked load, with the failed data quality check and the difference from the ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-load-reconciliation-desk/docs/screenshot.png)

## Try it

1. The page opens on **Monday: normal load**. The banner says every month matches the ledger.
2. Press **Tuesday: export sent twice**. The load is blocked, September is too high, and the check on repeated invoice lines shows **FAIL**.
3. Press **9 rows** next to that check. You see each repeated line, its amount, and the SQL that found it.
4. Tick **Keep only the newest copy of each invoice line**. All checks pass and the report is published. Untick it before moving on.
5. Press **Friday: export layout changed**. The load stops because a column was renamed, and **Note for the team lead** explains it. **Copy note** copies the text. Tick **Read net_amount as amount** to repair it.

## What it does

| Part | What it does |
|---|---|
| Five nights of files | A normal load, a file sent twice, credit memos, a customer missing from the CRM, and a renamed column |
| Repairs | Four switches, one for each business rule |
| Data quality checks | Each result, with the failing rows and the query behind them |
| Reconciliation with the general ledger | Ledger, warehouse, difference and running difference for each month |
| Revenue by customer | The report. A blocked night keeps the last good one |
| Note for the team lead | What failed, by how much, and what to confirm |
| Data mapping and business rules | Source field to warehouse column, also as a Markdown download |
| The SQL that runs | The same files the pipeline executes |

## Why it is built this way

- **The report is published only on a clean reconciliation.** Every month in the warehouse must equal the ledger figure, and every blocking check must pass. Otherwise the page keeps the report from the good load.
- **The warehouse never computes its own target.** Ledger totals land in their own table, apart from the invoice rows and the repairs, so a repeated or dropped row shows up as a difference.
- **Missing master data does not drop revenue.** A sale with no CRM account can be kept under Unknown customer. It then raises a warning, not a block.
- **Raw rows are kept.** Staging numbers the copies of each invoice line, newest first, so a repeated file is visible before it is removed.
- **A changed layout stops the load early.** The reader names the missing column and the column that replaced it, before anything is loaded.

![The nine repeated invoice lines and the query that found them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-load-reconciliation-desk/docs/rows.png)

## Architecture

```mermaid
flowchart LR
  E[ERP invoice CSV] --> L[Landing tables]
  C[CRM accounts JSON] --> L
  G[Ledger month totals] --> L
  L --> S[Staging] --> M[Dimensions and sales fact]
  M --> Q[Data quality checks]
  M --> R[Reconciliation]
  Q --> P{All clean?}
  R --> P
  P -->|yes| N[Publish report]
  P -->|no| K[Keep last good report and write a note]
```

## Stack

| Layer | Choice |
|---|---|
| Pipeline | Python and SQL: staging, dimensions, fact, reconciliation and checks in separate files |
| Warehouse | DuckDB, in memory, rebuilt for each run |
| API | FastAPI and Uvicorn |
| Page | One HTML file with plain JavaScript |
| Tests | pytest, checked with ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn loaddesk.api:app --app-dir src --port 8080
```

Then open `http://localhost:8080`.

## Technical details

- **Model:** a star schema with `fact_invoice_line` and the customer, item and date dimensions. Key 0 is reserved for the unknown customer.
- **Money:** amounts are `DECIMAL(12,2)`. Credit memos arrive as positive numbers and are stored negative.
- **Data:** generated in code, so every run starts from the same files. The ledger totals are generated from the invoices as issued, before any file fault is added. The CRM accounts stand in for an API response. No outside system is called.
- **Privacy:** nothing is stored. The page sends only the night and the chosen repairs.
- **Tests:** they cover each failure, its repair, a wrong repair, the column mapping and the API.
- **Not included:** a scheduler, a cloud warehouse, incremental loads and user accounts.
