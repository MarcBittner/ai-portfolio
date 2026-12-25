# Where should each analytics query live?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tiered-workload-placement-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A store that serves customers must stay fast while heavier reporting grows beside it. The hard
choice is where each kind of query should run. This app times five sample queries on three
kinds of storage, then places each one by speed, cost and how much it disturbs the others.

**Live demo: [tiered-workload-placement-bench.demo.tanglement.ai](https://tiered-workload-placement-bench.demo.tanglement.ai)**

The data is invented and generated from a fixed seed.

![The placement table with a tier chosen for each workload](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tiered-workload-placement-bench/docs/main.webp)

## Try it

1. Read the **Placement** table. Each row shows the chosen tier and, for any tier ruled out, why.
2. In the dashboard row, change **Target ms** to 0.5 and press **Re-place with these targets**. If no tier meets 0.5 ms, the row turns amber and says so.
3. Read the table under "Isolation": the dashboard query's time alone, then while two full-table scans run on the same tier.
4. Press **Draft the architecture note**. The reply says whether a model or code wrote it, and why a model draft was rejected.
5. Type a new workload, 3 to 300 characters, in the box under "Where would a new workload go?" and press **Match**. You get the closest measured shape and where that shape was placed.

## What it does

| Part | What it does |
|---|---|
| Placement | Each workload, its target, the tier, p95, cost and why any tier was ruled out |
| Measured latency | Median and p95 for each workload on each tier |
| Isolation | Dashboard p95 alone and under two scans, per tier |
| Architecture note | A short note drafted from the placement table |
| New workload | Matches a sentence to one of five measured shapes |

## How the AI is kept honest

- **Code decides the placement.** It takes the cheapest tier whose p95 meets the target. For a heavy scan, the row store or serving tier is ruled out if scans there slow light queries 1.5 times or more. If no tier qualifies, the fastest is shown and marked as missing the target.
- **The timings are measured.** The three tiers are SQLite, DuckDB in memory and DuckDB over a Parquet file on one thread. They are timed when the app starts and when you press **Re-run the benchmark**. The table is small, so the times are too.
- **The note's figures are checked, but not all of them.** The draft must quote each workload's p95. A figure such as 987654 rejects the draft when nothing measured, no cost, target or workload name is close to it. Numbers in words or with commas, small whole numbers and digits stuck to letters can slip through. It does not check that a figure sits beside the right workload.
- **The model picks a shape, not a tier.** A reply with other text is dropped and a keyword count chooses instead, parts of words included. With no hit it picks the dashboard. The match uses the built-in targets, not the ones you typed.
- **It works without a model.** Code writes the note and matches by words, and the page says so.

![The isolation table and an architecture note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tiered-workload-placement-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Placement rule]
  A --> M[Note and match checks]
  M -.-> L[Model gateway, optional]
  A --> Q[Benchmark runner]
  Q --> S[(SQLite row store)]
  Q --> D[(DuckDB in memory)]
  Q --> P[(Parquet file)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Engines | SQLite and DuckDB |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn tierbench.api:app --port 8080
```

## Technical details

- **Data:** 250,000 invented decisions for 200 tenants, built with a fixed seed. `TIERBENCH_ROWS` changes the size.
- **Workloads:** one lookup by id, the 50 latest decisions of a tenant, a seven-day dashboard, a full-table rollup and an average of eight features for each tenant.
- **Timing:** one warm-up run that is not counted, then repeated runs on a new connection for each tier.
- **Cost:** median time multiplied by assumed hourly rates: row store 2.0, serving 3.5, batch 0.6. These are units, not a price list.
- **Model:** `LLM_GATEWAY_URL` points at a chat-completions endpoint that needs no key. A rate-limited or offline answer counts as no model.
- **Tests:** the engines agree on row count and total amount, the placement rule, the number check, and the API with no model.
- **Limits:** the engines stand in for three roles and are not any vendor's product. Scan pressure comes from two threads, not real traffic.
