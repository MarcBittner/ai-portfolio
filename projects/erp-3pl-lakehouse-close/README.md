# Weekly close across orders, warehouse and retail sales

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://erp-3pl-lakehouse-close.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Delta Lake](https://img.shields.io/badge/Delta_Lake-003366)](https://delta.io/)

A drinks brand has orders in its business system (ERP), shipments from an outside warehouse (3PL)
and can sales from shops. They often disagree. This app shows where they
differ and whether the week's numbers are ready.

**Live demo: [erp-3pl-lakehouse-close.demo.tanglement.ai](https://erp-3pl-lakehouse-close.demo.tanglement.ai)**

All data is invented.

![The weekly close page with data loaded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-3pl-lakehouse-close/docs/main.webp)

## Try it

Visitors share the demo's data, so another person's clicks can change what you see.

1. Press **Reset**, then **1. Load Monday files**. The week is held with three checks failing and $3,048 in dispute.
2. The page asks what warehouse code WH-GNL-12B is. Choose **Ginger Lime 12 pack** and press **Save mapping**. The dispute drops to $1,968.
3. Press **2. Load Tuesday corrections**. The banner says the week is ready to publish.
4. Press **3. Replay last load**. The page reports that the replay changed 0 silver rows.

## What it does

| Part of the page | What it shows |
|---|---|
| Banner and cards | The week's status, then invoiced dollars, cases shipped and retail sell-through |
| Checks before the week is published | Four checks, each marked PASS or HOLD |
| Order lines: invoiced against shipped | Each order and product, with status and dollars in dispute |
| Quarantined rows | Rows set aside, with the reason |
| What the last load changed | Rows read, inserted, updated and rejected for each feed |
| Delta tables | Version, row count and last operation |
| Retail sell-through by store and product | Cans sold against cans shipped |
| Store master history (type 2) | Each store's region with its start and end dates |
| Gold SQL for the order lines | The query behind the order table |

## Why it is built this way

- **Four checks decide the banner.** They ask that something was loaded, no rejected row is waiting, ERP and warehouse item codes map to products and invoiced cases equal shipped cases. Limit: the first check does not confirm that each of the sources arrived, and there is no publish button.
- **Replaying a file does not undo a correction.** A stored silver row is updated only when the incoming one has a newer `updated_at`. Limit: a row that passes the checks and has a later timestamp overwrites the stored one.
- **A count typed as text is set aside, not guessed.** Monday's file has "3O" for thirty. The row goes to quarantine. Limit: the row checks cover key fields and counts, not every column.
- **A new warehouse code waits for a person.** **Save mapping** records the product someone picks. Limit: the app refuses a second mapping of the same code; **Reset** clears it, along with the loaded data. Until mapped, the code can count on both sides of the dispute figure.
- **Store history is dated.** One store moves from Central to East, and its order from before the move keeps Central. Limit: the order's region is in the `/api/state` response, not in the order table.

![The weekly close page, further detail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-3pl-lakehouse-close/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  F[Invented ERP, 3PL, retail and store files] --> A
  A --> B[(Bronze: raw rows)]
  A --> C[Row checks]
  C --> Q[(Quarantine)]
  C --> S[(Silver: orders, shipments, sales, stores)]
  A -->|seed and saved mappings| X[(Silver: code crosswalk)]
  S --> G[(Gold: order lines, sell-through, store history)]
  X --> G
  G --> K[Figures and checks]
  Q --> K
  K --> A
```

A separate PySpark job, `spark/job.py`, runs the same gold SQL. The web app does not call it.

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Tables | Delta Lake, written with delta-rs (the `deltalake` package), with PyArrow |
| Second engine | PySpark with `delta-spark`, optional |
| Page | One HTML file with its own script |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Git and Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/erp-3pl-lakehouse-close
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn lakeclose.api:create_app --factory --port 8000
```

Then open http://localhost:8000.

## Technical details

- **Storage:** tables go to a `lakeclose` folder in the system temp directory, or to `LAKE_DIR`. Do not point `LAKE_DIR` at a folder with other files in it, because they can be lost.
- **Privacy:** there is no sign-in. Anyone who can reach the app can load, map and reset.
- **Limits:** the app caps the load count at 20. The files are built in, with no upload.
- **Data:** two batches, Monday and Tuesday, covering six stores and four products.
- **Tests:** they cover the held week, the path to ready, replay, store history, table versions and the API. A separate test compares the Spark gold tables with the app's after loading both batches. To run it, with Java installed: `pip install -e '.[dev,spark]' && pytest tests/test_spark_parity.py`
- **Not included:** real ERP or 3PL connectors, scheduling and access control.
