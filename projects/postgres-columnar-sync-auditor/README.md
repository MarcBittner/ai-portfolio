# Database-to-warehouse sync auditor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://postgres-columnar-sync-auditor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)

A copy of a database that feeds reports can drift from the original without anyone noticing.
This app copies changes from Postgres into column files, compares the two, and has a model
explain a difference that code then checks.

**Live demo: [postgres-columnar-sync-auditor.demo.tanglement.ai](https://postgres-columnar-sync-auditor.demo.tanglement.ai)**

All orders are invented.

![A mismatch found after large values were lost on update, with a checksum per column](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/postgres-columnar-sync-auditor/docs/main.webp)

## Try it

1. Click **Large values lost on update**. Row counts agree, but the checksum of the note column does not.
2. Click **Ask the model why**. You see the verdict from the checks and a proposed repair.
3. Click **Draft the incident review**. You get a review, marked as written by the model or by a template.
4. Click **Approve and run**. The table is copied again and the new report reads MATCH.
5. Click **How much revenue did paid orders bring in per region?**, then **Try a destructive statement**. The second is refused.

The model is shared and free, so an answer can be slow.

## What it does

The app is one page with these parts.

- **Break the sync:** run a correct loader or one of four defects: ignored deletes, a redelivered batch appended again, large values lost on update, or a new column left behind.
- **Report:** match or mismatch, row and id counts, a checksum per column, and the sync log.
- **Diagnose and repair:** the model's cause, the verdict from the checks, a repair to approve, and an incident review.
- **Ask the warehouse:** a question in English or one of three samples, the SQL, the rows, and a comparison with Postgres. Columns that share a name can be reported as a mismatch.
- **What each check catches:** a table from real runs made when the service starts.

## How the AI is kept honest

- **The verdict comes from code.** Fixed rules read the comparison and name the cause. The rules were written for these four defects and know no others.
- **The model's diagnosis is accepted only when it agrees.** It must name the same cause, cite lines that exist, and include one that supports it. Its written reason is shown but not checked.
- **A drafted review is checked for numbers.** A run of digits found nowhere in the evidence swaps in a template. Other wrong claims, including a regrouped number, can pass.
- **Model SQL is limited before it runs.** It must be a SELECT statement and may name no table but orders. It does not cap how much work a query does, such as joining the table to itself.

![The model's diagnosis, the code's verdict and the proposed repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/postgres-columnar-sync-auditor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[(Postgres)] -->|logical decoding| L[Loader]
  L --> F[(Parquet files)]
  F --> D[DuckDB]
  P --> R[Comparison]
  D --> R
  R --> V[Verdict rules]
  R -->|evidence| G[Model gateway]
  V -->|checks the reply| G
  R --> W[Web page]
  G --> W
```

## Stack

| Layer | Choice |
|---|---|
| Source | Postgres with the built-in `test_decoding` plugin |
| Warehouse | Parquet files through pyarrow, merged by DuckDB |
| Server | Python, FastAPI, Pydantic, psycopg |
| SQL check | sqlglot |
| Model | A gateway with a chat completions API |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer, the Postgres server programs installed, and a user that is not root. `LLM_GATEWAY_URL` is optional.

```bash
cd projects/postgres-columnar-sync-auditor
pip install -e ".[dev]"
pytest -q
python -m colsync.evaluate
uvicorn colsync.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Change capture:** the loader peeks at changes and moves the replication slot forward afterwards. The demo redelivers a batch by peeking twice, and the correct loader skips what it already has.
- **Warehouse:** within a run, delta files are only added, and `manifest.json` lists them. A new run starts an empty folder. It is a small table format, not Iceberg.
- **Query check:** the same SQL runs on DuckDB, with outside file access off, and on Postgres, read only with a 3 second limit. Up to 50 rows are compared.
- **Scan size:** the bytes shown are a rough estimate from column names and a freshly written file, not a measurement of the query.
- **Without a model:** the checks, verdict and repair still work. A sample question uses a saved query, and other typed questions are refused.
- **Shared state:** one run is held for all visitors. A newer run by someone else replaces yours.
- **Data:** 600 orders from a fixed seed, then inserts, updates and deletes.
- **Limits:** there is no sign-in, and the repair copies the whole table, which a large one would not allow.
