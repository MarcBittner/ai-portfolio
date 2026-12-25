# Campaign gifts: rollups, query plans and questions in plain English

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://txn-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An analyst needs totals from a large table of campaign gifts, fast on filing deadline day, and wants to ask questions without writing SQL. This app shows the rollups, proves the index is used, and checks the SQL a model writes before running it.

**Live demo: [txn-ledger.demo.tanglement.ai](https://txn-ledger.demo.tanglement.ai)**

All the data is invented.

![The ledger dashboard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/txn-ledger/docs/main.webp)

## Try it

1. Open the live demo. Press **Total raised in 2024**. The answer shows the SQL that ran, a note that it passed the guard, and the total.
2. Press **Top 5 committees**. A table lists five committees by the sum of their gifts over $200.
3. Press **Surge: 1,000 queries**. The page shows throughput and latency figures from your run.
4. Read the query plan panel: a full scan before the index, a covering-index search after it.
5. Under the rollup, pick a cycle and press **Aggregate**. Each committee's money raised, gifts and donors appear.

## What it does

- **Dataset**: 60,000 seeded gifts to 12 committees over the cycles 2020, 2022, 2024 and 2026.
- **Query plan**: the plan for the main rollup, captured before and after the index is built.
- **FEC-style rollup by committee**: totals split at $200.
- **End-of-quarter surge**: runs from 1 to 20,000 rollup queries in turn and reports percentiles.
- **Ask in plain English**: a model writes SQL, a guard checks it, the database runs it.

## How the AI is kept honest

- **A guard reads the SQL first.** It rejects comments, a second statement, text that does not start with SELECT, and write words such as DELETE. Limit: it matches text, so a quoted table name is not checked and the schema table can be read.
- **The database blocks writes too.** The query runs with SQLite's query_only setting switched on. Limit: the setting does not restrict reading or running time.
- **You can see what ran.** The answer shows the SQL and which provider wrote it. Limit: the SQL can be valid and still answer a different question.
- **SQL from your own machine is checked the same way.** If your browser reaches a local Ollama, its SQL goes through the same guard on the server. Limit: a caller of the API can send any SELECT the guard accepts.

![An answer with its SQL](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/txn-ledger/docs/after.webp)

With no model at all, a fixed matcher writes the SQL. It knows a few question shapes, and a question it does not know gets the total raised.

## Architecture

```mermaid
flowchart LR
  Gen[Seeded generator] --> DB[SQLite in memory]
  Page[Web page] --> Api[FastAPI]
  Api --> Roll[Rollup and surge]
  Roll --> DB
  Api --> Route[Model or fixed matcher]
  Route --> Guard[SQL guard]
  Guard --> DB
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Database | SQLite, in memory |
| Page | One HTML file with its own script |
| Models | Anthropic, OpenAI, Ollama, OpenRouter or an HTTP gateway, each only if set up or reachable |

## Run it

You need Python 3.11 or later. No key is needed.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn txn_ledger.api:app --port 8016
```

Then open the local address on port 8016.

## Technical details

**Privacy.** Every gift and donor is generated. With a provider set up, your question is sent to it.

**Limits.** The table is not partitioned: a composite index stands in for what a larger database would partition by cycle. The surge runs queries one after another, so it measures query cost and not many users at once. At most 50 rows of an answer are returned. The guard does not limit how long a query runs. An error from the database is not caught.

**Data.** The generator uses a fixed seed, so the rows are the same on each start. The row count can be changed with `TXN_LEDGER_ROWS`.

**Accuracy.** The built-in question score compares the matcher with answers from the same matcher when no model is set up, so it is not evidence of accuracy.

**Tests.** `pytest -q` runs the suite; the live smoke tests are skipped unless pointed at a server.

**Not included.** No uploads, no sign-in, no stored history.
