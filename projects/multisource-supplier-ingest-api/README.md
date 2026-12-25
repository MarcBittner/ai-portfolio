# Supplier data intake from several sources

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multisource-supplier-ingest-api-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that tracks its suppliers gets the same facts in different file shapes, some of
them broken. This app reads each shape, rejects a feed with too many bad rows, and loads the
good rows so that a crash halfway does not load them twice.

**Live demo: [multisource-supplier-ingest-api-demo.tanglement.ai](https://multisource-supplier-ingest-api-demo.tanglement.ai)**

All customers, suppliers, plants and parts are invented.

![A validated feed with its rule table and the partition log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multisource-supplier-ingest-api/docs/main.webp)

## Try it

1. Press **Reset**, then **Validate** beside the first feed, the purchasing export. It is accepted with 0 of 240 rows bad. Press **Publish clean rows to the log**: the four partitions show what is waiting.
2. Press **Consume, crash after 100 rows**, then **Consume all (replay from last commit)**. Lag returns to 0, and the page reports 41 duplicate writes ignored.
3. Press **Validate** on the supplier portal pull. It is quarantined with 19 of 231 rows bad, and the publish button is greyed out.
4. Press **Validate** on the partner flat file (110 of 180 rows bad), then on the re-export. The re-export is accepted but adds little: 12 new records against 140 already held.
5. Under the search heading, press **Search** for `alder`, then pick the other customer in the drop-down. The results change to that customer's records.

## What it does

The app has one screen with three parts.

| Part | What it does |
|---|---|
| Incoming feeds | Four bundled feeds. Each **Validate** shows the verdict, a count per rule and an example row for a rule that failed |
| Partitioned log | Publishes clean rows, consumes them, simulates a crash and shows lag for each partition |
| Query | Searches one customer's records by supplier name or part number |

## Why it is built this way

- **One adapter per source shape.** A CSV row, a JSON document and a star-delimited line each become the same record. An EDI line without six parts is counted as bad. The JSON adapter reads only the first part in a document.
- **A quarantined feed is refused.** Publishing answers with an error until the feed has been validated and accepted. A feed with up to 2% bad rows is still accepted, and its bad rows are left out.
- **One supplier goes to one partition.** A checksum of customer and supplier picks it, so that supplier's records keep their order. Order across partitions is not kept.
- **A replay writes nothing twice.** The position is saved after each batch, and the store skips a record it holds, matched on customer, supplier, site, part and date. A correction with the same five values is skipped too.
- **A search reads one customer.** The service filters by customer and rejects an unknown one. The customer is a request setting: there is no sign-in, so anyone can choose either.

![A quarantined feed with the rules that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multisource-supplier-ingest-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[CSV, JSON and EDI feeds] --> A[Adapters]
  A --> V[Row rules]
  V -->|accepted| L[Log, four partitions]
  L --> C[Consumer]
  C --> S[(In-memory store)]
  B[Browser] --> Q[FastAPI service]
  Q --> S
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Log and store | Written for this demo, held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/multisource-supplier-ingest-api
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn supplieringest.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Rules:** the row can be read; the supplier id's form is checked; the country is one of eight codes; the lead time is read as a whole number of days from 0 to 365; the report date is from 2015 up to 1 December 2026.
- **Data:** the feeds are generated from fixed seeds. You cannot upload your own.
- **Shared state:** one store serves all visitors, and a restart or **Reset** returns it to the start. Numbers differ if someone else is using it.
- **Log:** it shows how a message broker behaves, inside one process. It is not a broker.
- **Interface:** `GET /api/feeds`, `POST /api/feeds/{id}/validate`, `POST /api/feeds/{id}/publish`, `POST /api/consume`, `GET /api/log`, `GET /api/search`, `POST /api/reset`, `GET /health` and `GET /` for the page.
- **Not included:** sign-in, saved data and a real broker or search cluster.
