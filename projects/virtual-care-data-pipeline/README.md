# Virtual Care Data Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://virtual-care-data-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A primary care clinic that mixes video visits and in-person ones wants to know how long patients
wait for care. The answer is built from booking, visit, claims and home device feeds, and any of
them can break. This app checks each delivery and holds back numbers that fail their tests.

**Live demo: [virtual-care-data-pipeline-demo.tanglement.dev](https://virtual-care-data-pipeline-demo.tanglement.dev)**

All patients, visits, claims and readings are invented.

![Hours to first visit, share seen within 48 hours, and waits by service line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/virtual-care-data-pipeline/docs/ops.webp)

## Try it

1. Press **1. Claims vendor changes format**, then open **Runs and alerts**. The vendor now sends money as text and new status codes, so 17 claim lines sit in **Quarantine**, each with its reason.
2. Press **Adopt claims contract v2**. The drops are replayed and the quarantine empties.
3. Press **2. Clinical system resends visits**. **Publish blocked** appears, the test `no_double_booked_visit` fails, and the tables that were held back are named. **Time to care** keeps the earlier numbers.
4. Press **Drop repeated visits**, then **3. Wearable clock goes wrong**. The resend now publishes, and readings dated in the future or with a heart rate of zero are set aside.
5. Open **Lineage and contracts** and press a table name, then open **Model datasets**. **Start over** resets.

## Screens

| Screen | What it does |
|---|---|
| Time to care | Median hours to first visit, share seen within 48 hours, waits by service line and market |
| Runs and alerts | Rows delivered, loaded and set aside per drop, failed tests, fixes |
| Lineage and contracts | What feeds each table, column meanings, contract rules, model SQL |
| Model datasets | Features as of each visit, and model scores against what happened |

## Why it is built this way

- **A bad row and a bad batch are handled differently.** A row that breaks its contract is set aside and the rest load. A problem that shows only across rows, such as one visit sent twice under two ids, is left to a dbt test that stops publishing. This covers the problems someone wrote a rule or test for.
- **The last good build stays on screen.** A drop with a failing error-level test is not published. A warning-level test does not stop it.
- **Model features are built as of the visit.** Claim money counts when the claim arrived, not on the date of service. The page shows how many visits a service-date join would change. Visit and device features assume those rows arrived when they happened.
- **Names stop at staging.** Later tables join on a hashed key, and a dbt test looks for name, birth date, phone and member id columns. It checks column names, not values.

![A blocked publish, with the failed test and the tables held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/virtual-care-data-pipeline/docs/blocked.webp)

## Architecture

```mermaid
flowchart LR
  F[Booking, visit, claims, device and roster feeds] --> C[Data contracts]
  C -->|rejected rows| Q[Quarantine]
  C -->|accepted rows| R[(DuckDB raw tables)]
  R --> M[dbt staging and mart models]
  M --> T{dbt tests}
  T -->|pass| P[Published numbers]
  T -->|fail| A[Alert, last good build kept]
  P --> B[Browser, served by FastAPI]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Transformation | dbt models and tests, compiled by dbt-duckdb when the image is built |
| Warehouse | DuckDB, in memory |
| API and page | FastAPI, plain HTML and JavaScript |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn caredata.app:app --port 8080
```

## Technical details

- **How a run works:** the app reads the compiled dbt manifest, creates each model in dependency order, then counts the rows each dbt test returns. It does not call the dbt command at request time.
- **State:** the browser sends which drops and fixes are on, and the server replays them from the start. The server keeps no per-visitor records.
- **Privacy:** the patient key is a hash of the member id with a fixed salt. That is enough for invented data, not for real health records.
- **Data:** generated from fixed seeds: 240 patients, 720 care requests over 90 days, then three drops.
- **Model scores:** no model runs. The generator writes each score from how often that member tends to return, plus noise.
- **Not included:** a scheduler, a streaming broker, a cloud warehouse, access control and HIPAA controls. The drops are batches that stand in for event and file feeds.
