# Slow query tracer for a market data API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://market-api-slow-query-tracer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Requests for trade history got slow, and a dashboard that says "the database" does not tell
you what to change. This app finds one cause for the slow requests, then tries a fix against
the same data.

**Live demo: [market-api-slow-query-tracer.demo.tanglement.ai](https://market-api-slow-query-tracer.demo.tanglement.ai)**

Trades and symbols are invented, and the milliseconds are modelled, not measured.

![A slow request with its time breakdown and the query behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/market-api-slow-query-tracer/docs/main.webp)

## Try it

1. The page opens on **A release drops an index**. Read the cause and the query plan, which scans the whole trades table.
2. Press **Add an index on trades (instrument_id, ts)**. The trial passes. Type a name and press **Approve and apply**.
3. Press **One query per symbol**, then the index fix again: rejected. Press **Look up all symbols in one query**: it passes.
4. Press **A three-minute blip**. Requests are slow, but the rule does not page.
5. Press **Run the eval**, then **Show the alert rules**.

## What it does

| Part | What it does |
|---|---|
| Incidents | Five injected faults |
| Paging | Error budget burn over one hour and five minutes |
| Trace | Where the slowest request spent its time |
| Evidence | A query plan, a Python profile or simulated host output |
| Trial | Four fixes run against the incident |
| Apply | A passing fix applied under a name, in simulation |
| Eval | Each injected fault replayed ten times |

## How the AI is kept honest

- **Code names the cause, not the model.** It adds up the span times of the slow requests. A second opinion from a model does not change the result.
- **The model is offered four causes.** A reply in an unexpected shape can fail the request.
- **A fix is tried before it is approved.** It passes if the modelled time comes down to 250 ms or less and any compared rows match. The page-size fix is timed per page and the host fix is simulated.
- **Apply needs a passing trial and a name.** The name is not checked against anyone and there is no sign-in. Nothing is changed on any server.
- **A short spike does not page.** Both burn rates must be over 14.4. Here the windows are computed from how long each invented fault lasts.

![The trial of a fix with its timing before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/market-api-slow-query-tracer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[api_under_test.py: spans]
  T --> D[(SQLite in memory)]
  A --> S[slo.py: burn rate]
  A --> C[attribute.py: cause]
  A --> R[trial.py: fix on the data]
  R --> D
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own browser script |
| Database | SQLite, built in memory |
| AI | An optional model gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No outside service and no key.

```bash
cd projects/market-api-slow-query-tracer
pip install -e ".[dev]"
pytest -q
python -m slowtrace.evaluate
uvicorn slowtrace.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser. Set `LLM_GATEWAY_URL` before starting to use the model button.

## Technical details

- **Data:** 96 instruments and 96,000 trades. Rows and query plans come from SQLite, and steps are counted in hundreds.
- **Latency:** spans are modelled amounts with a little seeded variation. It is not a benchmark.
- **Target:** 99% of requests within 250 ms.
- **Trials:** the new index is added only to a copy of the database. The other fixes are reads or arithmetic.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name.
- **Privacy:** pressing the model button with a gateway set sends it a summary of the trace, with any forwarded visitor address.
- **Eval:** five faults, ten runs each. The faults are injected, so it says nothing about unknown ones.
