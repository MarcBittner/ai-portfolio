# ELD Feed Delivery Console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eld-feed-delivery-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Trucks report where they are and how long the driver has worked through an electronic logging
device (ELD). Each provider sends this in its own shape, while insurers and finance firms want
one clean feed. This demo converts the pings, forwards them with the carrier's consent and
shows where they ended up.

**Live demo: [eld-feed-delivery-console-demo.tanglement.dev](https://eld-feed-delivery-console-demo.tanglement.dev)**

The providers, carriers, customers and pings are invented.

![The console after a burst of pings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eld-feed-delivery-console/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Send ping burst**. About 600 new events are stored and repeats are ignored. Under **Why events are held** you see NorthAxle, which has no published adapter, and some bad latitudes.
2. Press **Test adapter**: 0 of 4 sample payloads pass. In the text box, change the speed unit from mph to mps and add `"SLEEPER": "sleeper"` to the duty codes. Press **Test adapter** again (4 of 4), then **Publish and replay**. The held NorthAxle pings are processed.
3. Under Quickpay Factoring press **Break endpoint**, then **Send ping burst**. Deliveries retry, then turn into dead letters, and a page alert appears.
4. Press **Fix endpoint**, wait a moment, then press **Replay dead letters**. The dead letters go back to 0.
5. Press **Crash a worker mid-batch**. In normal use, with no one else sending, the message shows the same number queued before and after, and **Unaccounted** stays 0.

## What it does

| Part | What it does |
|---|---|
| Integrations | Shows stored and held events for each provider, and the most common reasons for holding them |
| NorthAxle adapter | Tests and publishes the mapping for the third provider |
| Customer webhooks and SLOs | Shows deliveries, success rate, latency and alerts for two customers |
| Latest position per vehicle | Lists the newest converted reading for each truck |

## Why it is built this way

- **The payload is stored before it is converted.** A value the converter rejects leaves the event held for later. The limit: some inputs break this. A RoadLog speed written as a whole number of about 400 digits stops the worker, and with it the deliveries.
- **The NorthAxle adapter publishes only after its four samples pass.** The test compares speed and odometer with what the truck reported, within half a unit. The limit: it does not compare time, position or duty status, so a wrong time format can pass.
- **The database is the queue.** A worker claims queued events with `FOR UPDATE SKIP LOCKED` and finishes them in one transaction. The limit: the crash button raises an error in the same processing step, run from the web request. It does not kill a process.
- **Consent is applied when a delivery is created.** A customer's queue gets readings only from carriers on its list. The limit: the lists are fixed in code, with no way to withdraw consent in the app.

![A failing customer endpoint with its dead letters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eld-feed-delivery-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Simulated providers] --> A[FastAPI app]
  B[Browser page] --> A
  A --> E[(PostgreSQL events)]
  E --> W[Worker thread]
  W --> N[adapters.py]
  W --> R[(Readings and deliveries)]
  R --> D[Simulated customer endpoints]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | PostgreSQL through psycopg |
| Signing | HMAC with `hashlib.sha256` |
| Page | One static HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and a PostgreSQL database you can throw away: the app and the tests drop and rebuild their tables.

```bash
cd projects/eld-feed-delivery-console
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@127.0.0.1:5432/dbname
pytest
python -m eldhub   # http://127.0.0.1:8080
```

The `Dockerfile` builds one image with PostgreSQL 15 inside.

## Technical details

- **Intake:** providers post to `POST /api/webhooks/{provider}`, which answers 202 once the payload is stored. With the same mapping, a repeated event id from a provider is not stored again, even if its content differs.
- **Delivery:** the signed message goes to a function inside the app that stands in for the customer. A failed delivery is retried after 1, 2 and 4 seconds, then kept as a dead letter.
- **Targets:** 99.9% delivery success and a p95 latency under 5 seconds.
- **Limits:** the demo refuses new events near 20,000. An event id with an escaped NUL character gets a server error.
- **Privacy:** there is no sign-in, visitors share the data, and startup clears it.
- **Tests:** they cover unit conversion, repeats, consent, the worker crash, adapter publishing, dead letters and signatures.
- **Not included:** real providers, outbound web requests, a streaming service and cloud setup code.
