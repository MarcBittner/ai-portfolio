# Keeping AI agent jobs correct when the worker running them fails

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

A program running an AI agent can crash or stall halfway through a job. This demo shows another
one picking the job up from its saved steps, without opening the same ticket twice.

The hosted demo is switched off. Run it on your own machine with the commands under Run it.

All data is invented.

![A run resumed by a second worker](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-run-engine/docs/main.webp)

## Try it

1. Open the local page and press **Run agent**. With the sample question, a query is written and run, a ticket is opened and a report appears.
2. Press **Kill the worker mid-run**. The worker dies after opening the ticket. The run resumes from the saved steps and there is still one ticket.
3. Press **Freeze the worker (zombie)**. If another worker is free it takes over, and when the first wakes up its write is rejected.
4. Press **Read another tenant**. The filter is refused.
5. Press **Run the race**, **Measure it** and **Compare policies**.

## What it does

| Part | What it does |
|---|---|
| Run an agent, then break the worker under it | Four saved steps, shared by three workers |
| What the model is allowed to ask the database | Checks a query filter against listed fields and operators |
| 16 workers race for 300 runs | Compares a find-then-update claim with one atomic claim |
| The claim query after 20,000 finished runs | Measures it with and without the index |
| One tenant floods the queue | Compares oldest-first with a per-tenant cap |

## How the AI is kept honest

- **The model proposes a query, code checks it.** Only listed fields and operators pass, and the engine adds the tenant afterwards. The limit: a permitted value that answers the wrong question passes.
- **A lease names the worker, a fence number guards writes.** A save lands only with the newest fence number. The limit: the ticket is written before the save, so the fence does not protect it.
- **A retry does not open a second ticket.** The ticket's key is built from the run and the step. The limit: this works because the ticket is a record in the same database.

![A frozen worker's write rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-run-engine/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> Q[(MongoDB: runs)]
  W[Three worker threads] --> Q
  W -->|question| M[Model gateway, optional]
  W --> V[Filter check]
  V --> D[(MongoDB: records and tickets)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Database | MongoDB, through PyMongo |
| Page | One static HTML file |
| Model | Optional, through a gateway address you set |

## Run it

You need Python 3.11 or later and a MongoDB server on `127.0.0.1:27017`, or set `MONGO_URL`.

```bash
pip install -e ".[dev]"
uvicorn agentengine.api:app     # http://127.0.0.1:8000
pytest -q                       # in-memory database, one test skipped
```

Set `LLM_GATEWAY_URL` to let a model write the filter.

## Technical details

- **Claim:** one `findOneAndUpdate` takes the oldest queued run, or one whose lease has expired, and raises its fence number.
- **Index:** status and creation time. A heartbeat renews the lease while a step runs.
- **Limits:** the workers are threads in one process and the database is a single node, with no failover or sharding. About 12 unfinished runs are accepted at a time.
- **Startup:** the app drops the run and ticket collections of its database when it starts.
- **Privacy:** with the model on, your question is sent to the gateway.
- **Data:** generated records for two sample tenants.
- **Tests:** they cover claims, crash recovery, the fence, filter checks and the fair policy. Set `MONGO_URL` to run them against a real server.
