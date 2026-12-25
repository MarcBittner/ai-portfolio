# Data Center Telemetry Platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://datacenter-telemetry-platform-slice.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Companies that rent space in data centers need to see temperature and power for their own
racks and nobody else's. This is a small working slice of such a service: one shared store,
three separate operators, one API, and an assistant that answers questions.

**Live demo: [datacenter-telemetry-platform-slice.demo.tanglement.ai](https://datacenter-telemetry-platform-slice.demo.tanglement.ai)**

The operators, sites and readings are invented.

![The page with a signed token and the isolation checks passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-telemetry-platform-slice/docs/main.webp)

## Try it

1. Keep the first operator, Acme Colocation, choose **write** in the second list, and press **Get a token**. The page shows the operator, the scope and a lifetime in seconds.
2. Press **Read another tenant's rack with this token**: the answer is HTTP 404. Then press **Run every check** to see each isolation check pass.
3. Press **Run the latency check**. A table shows the time of each query against its target.
4. Press **Send a good batch**, then **Send the same batch again**: the second time the readings are counted as duplicates. Press **Send a bad batch**, then **Show dead letters** to read why each was rejected.
5. Press **Ask** to find the hottest racks. Then press **Another tenant's rack**: the tool refuses.

## What it does

| Part | What it does |
|---|---|
| Sign in as a tenant | Issues a signed token for one operator, to read or to write |
| Published data model, v1 and v2 | Shows the version history. The old `/v1/assets` shape is built from the new one |
| Isolation at the data layer | Tries to reach another operator's data and shows the result |
| Retrieval against a latency target | Times a 6-hour raw query and a 72-hour query, on hourly summaries and on raw points |
| How site data enters | Takes batches of readings and keeps rejects with a reason |
| Ask in plain language | Keyword rules pick a tool; the answer is built from its output |

## How the AI is kept honest

No model picks a tool or reads the store. If you tick the box, a model may reword an answer.

- **The `/v1` and `/v2` data routes take the operator from the signed token.** A header or query value naming another operator does not change the result. The limit: the demo gives any of the three tokens to whoever asks.
- **The assistant reaches data through declared tools.** Each runs with the token's operator. The limit: the router matches keywords, so a question that names another operator's site can get an answer about your own racks.
- **A reworded answer is checked for numbers.** It is dropped when it holds ordinary digits that are not found in the tool's facts, or the word "tenant". The limit: this is a text match, so a short number inside a longer one passes, and so do numbers written as words.
- **Rejected readings are kept with a reason.** A wrong unit, or a time too old or too far ahead, is set aside with its reason. The limit: some malformed input is not set aside. It can be counted as a duplicate or fail the request.

![The latency table with each query against its target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-telemetry-platform-slice/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> T[Token check] --> S[Scope: queries filtered by operator]
  T --> I[Ingest checks] --> S
  T --> R[Question router] --> U[Tools] --> S
  S --> D[(SQLite in memory)]
  U -->|facts, optional| M[Model gateway]
```

By default, a series of 6 hours or less reads raw points and a longer one reads hourly summaries.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Store | SQLite in memory |
| Tokens | Signed with `hmac` and `hashlib` from the Python standard library |
| Page | One static HTML file |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/datacenter-telemetry-platform-slice
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn dtp.api:app --port 8000
```

For reworded answers, set `LLM_GATEWAY_URL` first. No API key is sent.

## Technical details

- **Known fault:** the "Power by hall" button fails with a server error, because the query names a column that does not exist.
- **Data:** 3 operators, 108 sensors and 93,312 readings over three days, built at start from a fixed seed.
- **Privacy:** when the box is ticked and a gateway is set, the tool's facts go to the model, with asset ids and values.
- **Signing key:** set `DTP_SECRET`. Without it a demo key written in the code is used.
- **Ingest:** new readings are not added to the hourly summaries.
- **Shared state:** visitors to the demo write to the same store, which is lost on restart.
- **API:** the OpenAPI description is at `/openapi.json`.
- **Not included:** user accounts, message queues, a time-series database and real sensors. The latency figures come from a small in-memory store.
