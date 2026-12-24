# Multi-ERP Planning Tie-Out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-erp-planning-tieout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A manufacturer that grew by buying companies has three order systems that disagree on item numbers,
units and calendars. Before the monthly sales and operations planning (S&OP) meeting, this app turns
their files into one shipment table, shows that it ties to each system, and holds back what it cannot prove.

**Live demo: [multi-erp-planning-tieout-demo.tanglement.dev](https://multi-erp-planning-tieout-demo.tanglement.dev)**

The companies, items and amounts are invented.

![Tie-out screen: three systems with sender's total, planning table, held and not accounted for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-erp-planning-tieout/docs/screenshot.png)

## Try it

1. The first screen says **Not ready**: $159,642.14 is held. The top case is a history item without a SKU, which blocks four family totals. Press **Map to** FLR-WAX-750. $70,191.38 moves into the planning table.
2. The next case is a pack size. At 24 a case the item sells for $1.89, against a list price of $3.89. Press **Use** 12 eaches.
3. Press **Map to** SPR-LEM-750, the candidate with the same barcode. Three small cases stay held, 0.68% of value. Press **Publish** Period 7 and Period 8. The gaps are named in the release.
4. Open **Planning table** and press the West number for FLR-WAX-750. You see the file line, the shares, and where the left-over eaches and cents went.
5. Open **Files** and press **Cut off the last 12 lines**. The file is refused because checksum, rows, quantity and amount miss the manifest. The last good copy stays in use.

## Screens

| Screen | What it does |
|---|---|
| Tie-out | Each system's control total against what is in the table, held, left out or missing, and the queue of decisions |
| Planning table | Eaches and net sales by SKU, period and customer, with the share that was split by rule |
| Rules | Decisions as sentences with undo, the planning calendar, the held limit and the run log |
| Files | The raw extracts with their manifests. Edit or break one and land it again |

## Why it is built this way

- **A total that ties can still be wrong.** Control totals are in cases, so a wrong pack size passes them. The app compares the price per each with the list price and holds the item when it is under 60% or over 167%. A smaller error passes, and so does a wrong SKU at a similar price. West's item history is not checked by price.
- **An unmapped history item holds the family total.** West sends one total per family, customer and fiscal period. If one item in the history has no SKU, the row waits, because its share would land on other SKUs. The item can't be left out or mapped to another family. A customer without history is split by a basis you choose, which is an estimate.
- **Eaches and dollars are split separately.** Eaches follow history eaches and dollars follow history dollars, so a 5 litre refill keeps its price. Left-over eaches and cents go to the largest remainders, and the parts add up to the file line. The split is still an estimate: it assumes Periods 7 and 8 sold in the mix of Periods 4 to 6.
- **The coarsest calendar leads.** Two systems know the day, one knows only the fiscal period, so fiscal periods need no guessed dates. Choose **Calendar months** and West is divided by weekdays without a holiday calendar, and only July is complete enough to publish.

![One family total split over three SKUs, with shares and left-over cents](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-erp-planning-tieout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[IBM i report, SAP and JD Edwards extracts] --> L[Landing checks against the manifest]
  L --> B[Bronze: raw lines]
  B --> S[Silver: SKU, eaches, US dollars]
  S --> H[Held lines and the decision queue]
  S --> G[Gold: planning table]
  G --> T[Tie-out and publish gate]
  H --> T
  R[Rules in the browser] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Pipeline | DuckDB in memory, SQL files in `src/tieout/sql` for bronze, silver, gold and tie-out |
| API | Python, FastAPI, Pydantic |
| Screen | HTML, CSS and JavaScript without a build step |
| Tests | pytest, with split and tie-out cases worked out by hand |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/multi-erp-planning-tieout
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn tieout.main:app --port 8080
```

## Technical details

- **Privacy:** rules and pasted files live in the visitor's browser and travel with each request. The server writes none of them to disk. The last four results from the sample files stay in memory to answer faster. Results from pasted files do not.
- **Restart:** rules stay in the browser, and each answer is rebuilt from the sample files and the rules that were sent. The same input gives the same run number.
- **Data:** `tools/make_sample.py` writes the sample: a paged IBM i report with trailing minus signs, SAP billing lines whose credits carry no sign, and JD Edwards totals with implied decimals.
- **Limits:** 300,000 characters and 5,000 lines a file. The sample covers Periods 7 and 8 of 2026.
- **Not included:** a Databricks workspace, live ERP connections, RPA, inventory, open orders, and hierarchies that change over time. DuckDB stands in for the lakehouse, and the SQL was not run on Databricks.
