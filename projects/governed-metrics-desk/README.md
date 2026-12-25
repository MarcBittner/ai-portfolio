# Governed metrics desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-metrics-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)

Two teams get different sales figures for the same month, and a broken overnight load can
reach a report unnoticed. This app gives each number one definition,
holds back a morning load that fails its checks, and answers questions in plain words.

**Live demo: [governed-metrics-desk-demo.tanglement.dev](https://governed-metrics-desk-demo.tanglement.dev)**

The store, its factories and all orders are invented.

![The morning checks, and shipping on time by factory](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-metrics-desk/docs/main.webp)

## Try it

1. The page opens with **Which factory is shipping late?** already answered. Without a model, Factory 3 is at the top with 79.3% shipped on time. Open **SQL that ran** to see the query.
2. Under **Morning load** choose **Half of yesterday's orders never arrived** and press **Run load and checks**. **Volume** and **Anomaly** fail, the banner says **Held**, and the answer below does not move.
3. Press **What is our profit margin?** The app says "margin" is not a defined number yet, and the question appears under **Requests for new numbers**.
4. Read **Why two reports disagree**. It goes from $1,199,102 of gross sales down to $1,078,808 of net revenue, one deduction at a time.
5. Press **Reset** to go back to the good load. The answer and the list of requests are cleared too.

## What it does

| Part | What it does |
|---|---|
| Is this morning's data safe to use? | Four sample loads, one good and three broken, each run through seven checks |
| Ask a question | Reads a question in plain words, or takes a number, a split and a period from lists |
| Why two reports disagree | The steps from gross sales to net revenue for the last 4 weeks |
| Requests for new numbers | The last five questions of up to 200 characters that got no number |

## How the AI is kept honest

- **The model picks, code writes the SQL.** A language model may return only the name of a number, a split and a period. If one of the three is not one the app defines, its answer is dropped and word matching reads the question. A model can still pick the wrong number from the list, so the definition is printed above the result. If it answers that no number fits, word matching still tries.
- **Listed gap words are refused before the model.** `metrics.yml` lists words such as margin, profit and inventory under `not_defined`, and a question that holds one of them, spelled as listed, stops there. A listed word with a letter a to z right before or after it is not matched: without a model, "What are our sales margins?" is answered with net revenue.
- **A load that fails a check stays out of the reports.** Reports read a published copy, which is replaced only when the checks pass. The checks see only what they measure. In a test, a load with more than a third of yesterday's orders missing still passed, and the returns feed has no freshness check.
- **Lists and questions share the numbers and splits.** Both take them from `metrics.yml`; the periods are set in the code. The table under **Why two reports disagree** has its own query, which also adds up cancelled orders, discounts and refunds.

![A load on hold, with the checks that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-metrics-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Sample load] --> R[Raw tables in DuckDB]
  R --> M[Compiled dbt models]
  M --> T{Compiled dbt tests}
  T -->|pass| P[Published daily summary]
  T -->|fail| H[Held, old summary stays]
  Q[Question] --> W[Word list and word matching]
  W --> L[Language model, optional]
  L -->|names only| S[metrics.yml to SQL]
  W --> S
  S --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Data | DuckDB, dbt models and tests |
| Definitions | YAML in `metrics.yml` |
| Model | Optional, over a chat completions request |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The first run compiles the dbt project.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn metricsdesk.app:app --port 8080
```

Then open http://localhost:8080. `LLM_GATEWAY_URL` turns the model on. The request carries no key and no model name, so it needs a gateway that adds them.

## Technical details

- **Privacy:** there is no sign-in. Visitors share one warehouse, one load and one list of requests, so others can read a refused question. With a model on, a question sent to it carries the `X-Forwarded-For` text before the first comma, or "anon" without that header.
- **Checks:** freshness of orders and shipments, order volume, revenue against the same weekday, one row per order, order ID and date present, and known sales channels.
- **Cost:** reports read a daily summary of 13,134 rows, not the 24,056 orders behind it.
- **Questions:** up to 200 characters. There are no filters, and the period is 4 or 13 weeks. Without a model, "revenue in Canada" and "revenue last year" both get the last 4 weeks for all regions.
- **Data:** 112 days of orders, the same on each run. The calendar is fixed at 2026-12-21.
- **Not included:** a cloud warehouse, a scheduler, sign-in and per-user access.
