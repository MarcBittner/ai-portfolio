# Sharded Postgres query router

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sharded-postgres-query-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When one database gets too big, teams split it into pieces, and a query can then
return wrong totals without any error. This app routes queries across the pieces
and compares each answer with an unsplit copy.

**Live demo: [sharded-postgres-query-router.demo.tanglement.ai](https://sharded-postgres-query-router.demo.tanglement.ai)**

All customers and orders are invented.

![A grouped query split across four shards and checked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sharded-postgres-query-router/docs/main.webp)

## Try it

1. With the first statement selected, press **Route it**. One shard answers, and the rows match the unsplit copy.
2. Pick **Revenue by region**, then press **Route it**. You see the query sent to each shard and the query that merges the parts.
3. Under Try a wrong proposal, press **Average of per-shard averages**. It is rejected because the rows differ.
4. Pick **Top customer per region (window function)** and press **Ask the model for a rewrite**. The model answer is accepted or rejected, with a stored rewrite as fallback.
5. Open **Reshard** and press **Run it and lose one live write**. The check finds the missing row and blocks the cutover.

## What it does

| Part of the page | What it does |
|---|---|
| Route | Plans a statement as one shard, scatter-gather, rewrite or blocked, and runs supported reads |
| Try a wrong proposal | Shows fixed wrong answers being judged |
| Reshard | Rehearses a move from two shards to four |
| Eval | Runs the guided statements, wrong proposals and reshard drill |

## Why it is built this way

- **Results are compared with an unsplit copy.** A read that returns rows is shown with a comparison against one database holding all the rows. Limit: it proves a match on this data only, and some Postgres syntax ends in a server error.
- **A model rewrite must earn its place.** It has to be two SELECT statements, one for the shards and one to merge, and return the same rows. Limit: a wrong rewrite that matches on this data would pass.
- **Cutover waits for the check.** Row counts and checksums of the new shards must match the old rows first. Limit: it is a rehearsal in memory, with a fixed set of forty writes.

![A reshard with a lost write and a blocked cutover](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sharded-postgres-query-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Statement] --> P[Planner]
  P --> S[Shard databases]
  P --> M[Model or stored rewrite]
  M --> S
  S --> G[Merge at the router]
  G --> C[Compare with unsplit copy]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| SQL planning | sqlglot, reading Postgres syntax |
| Databases | SQLite in memory, standing in for Postgres |
| Page | One static HTML page with a small script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. No model or key is needed.

```bash
cd projects/sharded-postgres-query-router
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && python -m shardrouter.evaluate
uvicorn shardrouter.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** 400 customers and 6000 orders, generated from a fixed seed and placed by a hash of customer id. A small regions table is copied to each shard.
- **Shards:** choose 2, 4 or 8 on the page.
- **What needs a rewrite:** window functions, common table expressions, some subqueries, and joins such as orders to orders by region. The model path or a stored rewrite handles some of them; the rest get no answer.
- **Differences from Postgres:** SQL is parsed as Postgres but runs on SQLite, so behaviour can differ.
- **Safety:** the demo runs the reads you type against invented data in memory. Do not reuse it in front of a real database.
- **Eval:** the guided statements at each shard count, four wrong proposals and two reshard drills. It gates these rules, not real workloads.
