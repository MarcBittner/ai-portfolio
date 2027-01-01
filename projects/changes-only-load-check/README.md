# Changes-only load check: do the numbers still match?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://changes-only-load-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)](https://delta.io/)

A manufacturer wants its nightly load to take only what changed, and must show the totals stay the
same. This app loads one night both ways and compares them line by line, for each kind of reader.

**Live demo: [changes-only-load-check-demo.tanglement.dev](https://changes-only-load-check-demo.tanglement.dev)**

All plants, products, orders and figures are made up.

![Both ways side by side with totals per plant and month marked equal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/changes-only-load-check/docs/screenshot.png)

## Try it

1. Under **What goes in: one night of changes**, choose **A change arrives after its correction** and press **Run both ways**. You see "Equal: all 24 lines of totals match." The old way read and wrote 1,204 rows. The new way read 14 changes and wrote 304 rows. A sentence shows why order 1954 keeps 135 pieces.
2. Under **Who is reading?**, choose **Plant manager, River Plant**. Six lines remain, over 302 orders, still equal. Load sizes are replaced by a note.
3. Choose **Finance reader**. You see invoiced orders only: 929 of them, still equal.
4. Choose **Whole firm**. Then choose **An order is deleted in the order system** and press **Run both ways**. Both ways now hold 1,203 orders.

**Show me around (4 steps)** walks through the late night. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Old way | Replaces the whole table with what the order system holds |
| New way | Merges only the night's changes into last night's table |
| Comparison | Orders and amount per plant and month; a differing line lists its orders |
| Reader | Filters rows by the reader's plants and order stages |
| Second run | Applies the night again; rows must not change |

## Why it is built this way

- **The change number decides, not the arrival time.** The source numbers every change. Before merging, one change per order is kept, the highest. A row changes only if the incoming number is higher. A test shows that merging by arrival time gets the late night wrong.
- **A delete is a mark, not a removal.** The row stays with a deleted flag and leaves the totals. An older change arriving later cannot bring it back.
- **Readers are filtered before anything is added up.** One rule compares each row's plant and stage with the reader's properties. A test changes, adds and removes hidden rows and checks that a restricted reader's answer stays identical.
- **Load sizes go only to a reader who may see every row.** Rows read and written count all orders, so they would give hidden ones away.
- **Random nights check the merge.** 200 generated nights, with repeats, late changes, deletes and split delivery, must match a full load. The image build runs them and fails otherwise; the page shows the count.

![One plant manager's view after a late change, with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/changes-only-load-check/docs/detail.png)

## Who runs it this way

- [Delta Lake: table deletes, updates and merges](https://docs.delta.io/latest/delta-update.html). It says to keep only the latest change for each key before merging change data, using a time or other ordering id.
- [Unity Catalog: attribute-based access control](https://docs.databricks.com/aws/en/data-governance/unity-catalog/abac/). It describes row filter policies that can use attributes of the user. This demo applies the idea in its own code.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[app.py: FastAPI]
  A --> R[run.py: one night]
  R --> S[data.py: made-up order system]
  R --> L[lake.py: full load and merge]
  L --> T[(Two temporary Delta tables)]
  R --> F[readers.py: row rule]
  F --> C[compare.py: line by line]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tables | Delta Lake through the `deltalake` package, with `arro3` tables; no Spark |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/changes-only-load-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m changeload.random_nights
python -m changeload
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no stored visitor data and no typed input. Any visitor can pick any reader, so the reader switch shows the rule and does not protect anything.
- **Limits:** one run at a time. Two tables are built in a temporary folder for each run and then deleted.
- **Data:** 1,200 orders before each night, in four plants and six months, from fixed seeds.
- **Tests:** repeats, late changes, deletes, reader leaks, random nights, refused requests.
- **Assumptions:** the source gives every change a rising number and the whole row. An order never moves to another plant or month.
- **Left out:** reading changes from a real database, streaming, schema changes, column masking and sign-in.
- **Main choice:** merge into tables split by plant and month. The option not taken, rebuilding each touched plant and month from the source, needs the source rows again.
- **At ten times the size:** each file holds about ten times the rows, so one change copies about ten times more. Finer splits would be the first thing to measure.
- **Law:** the demo holds no personal data. Real orders that name people would bring privacy duties, which are not assessed here.
