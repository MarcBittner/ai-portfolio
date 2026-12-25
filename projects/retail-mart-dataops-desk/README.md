# Retail shelf-analytics mart desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retail-mart-dataops-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Retail clients trust a shelf report only if a bad feed, an open table or a runaway query is caught
before it reaches them. This app runs a daily data load and shows each of those being caught.

**Live demo: [retail-mart-dataops-desk.demo.tanglement.ai](https://retail-mart-dataops-desk.demo.tanglement.ai)**

All data is invented: companies, stores, products and prices.

![A daily load with data tests failing and bad planogram rows held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retail-mart-dataops-desk/docs/main.webp)

## Try it

1. Press **Planogram feed drift**, then **2. Run the guided pipeline**. Three tests fail, three bad rows are held with reasons, and the rerun passes.
2. Press **Access policy regression** and run it. Three findings are fixed: unmasked personal data, a raw table open to client readers and a missing client row filter.
3. Press **Runaway dashboard query** and run it. A 900 MB export is blocked, with a filtered rewrite that would scan 210 MB.
4. In the question box under **Ask a governed metric question**, type `How many ops issues are still open?` and press **Ask**. You see the metric, its definition, its SQL and its lineage.
5. Press **Run eval** to check the four sample runs.

## What it does

The app is one page. A run shows these parts.

| Part | What it does |
|---|---|
| Feeds | Source row counts, inbound batches with checksums, and client extracts |
| Models and tests | 11 SQL models in the style of dbt, and 13 data tests, run again after rows are held |
| Access | Sample access requests with previews, and a check for three kinds of mistake |
| Cost guard | Estimated scan size and cost per query, against a cap and a monthly budget |
| Metrics | Five named metrics with their values |

## How the AI is kept honest

- **The model picks, code queries.** A model may name one metric from the catalog. Code runs that metric's stored SQL, so the question text does not become a query. A wrong pick from the catalog is not caught.
- **Unknown names are replaced by rules.** If the model names something outside the catalog, or no gateway is set, keyword rules choose the metric. With no keyword match, the app says no metric matches.
- **The model's note is not checked.** When the model's pick is accepted, its note is shown beside the answer. The number comes from the SQL.
- **Bad planogram rows are held.** When a test fails, rows of the newest planogram batch with an unknown product or a facing count below one are moved aside with a reason. Other feeds are not cleaned this way.
- **The access fix is prepared.** The app finds the three mistakes and swaps back the written role set. It does not work out a fix of its own.

![A blocked export with its filtered rewrite](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retail-mart-dataops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[engine.py: runs and eval]
  E --> W[warehouse.py: in-memory SQLite]
  W --> D[domain.py: invented data, SQL, roles]
  E -->|optional| M[model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Store | SQLite, held in memory and built for each run |
| Page | One HTML file with its own script |
| Model | Optional, through a gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/uvicorn martdesk.api:app --port 8000
```

Without `LLM_GATEWAY_URL`, keyword rules choose the metric.

## Technical details

- **Cost figures:** scan sizes are estimated from listed table sizes and a set share of each. The cap is 250 MB per query and the budget $25 a month, at $6.25 per TiB.
- **Extracts:** each client extract lists its catalog and planogram batches, their checksums and the model versions.
- **API:** `GET /health`, `/api/meta`, `/api/eval`, and `POST /api/run` and `/api/ask`.
- **Privacy:** there is no sign-in. A model request carries the question, typed or stored with the sample, the metric list and an address from the forwarding header.
- **Tests:** they cover the four runs, quarantine, access fixes, the cost limit, extract tracing and rejection of an unknown metric.
- **Not included:** a real warehouse or cloud account, scheduling and sign-in.
