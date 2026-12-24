# Bathroom Sensor Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bathroom-sensor-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Smart toilet seats in senior living homes scan what residents leave behind, so care staff can spot
bleeding, dehydration or infection early. That only helps if the scans reach the staff. This demo runs
the whole chain and lets you break it: cut the Wi-Fi, break the care-record system, ship bad firmware.

**Live demo: [bathroom-sensor-pipeline-demo.tanglement.dev](https://bathroom-sensor-pipeline-demo.tanglement.dev)**

All residents, seats and readings are invented, and time is simulated.

![Pipeline counts, on-call list and care alerts after one simulated hour](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bathroom-sensor-pipeline/docs/main.webp)

## Try it

1. Press **Reset**, then **Run 1 hour**. **Care alerts** fills with four rows. Press **Trace** on the row for possible GI bleeding to see the scan image, each step it took and the message sent to the care record.
2. Press **Cut Wi-Fi at Harbor House**, then **Run 1 hour**. **Held on seats** goes up to 12, and **On-call** opens one incident for the whole building.
3. Press **Restore Wi-Fi at Harbor House**, then **Run 15 minutes**. **Held on seats** returns to 0. The returning link sent uploads twice, and **Duplicates ignored** shows 15.
4. Press **Break the care-record API**, then **Run 1 hour**. Two alerts end as dead letters. Press **Fix the care-record API**, **Replay dead letters** and **Run 15 minutes**. **In care record** equals **Care alerts** again.
5. Press **Release firmware 2.5.0**, then **Run 15 minutes**. Two corrupt uploads are refused and the release is rolled back. Press **Run 15 minutes** again, and the seats have sent those scans.

## What it does

| Part | What it does |
|---|---|
| The chain | Counts at each stage, from scans held on seats to alerts in the care record |
| On-call | Open and resolved incidents, each with a short instruction |
| Care alerts | What was found, for which room, and whether the care record has it |
| Trace | The path of one alert: image, steps and outgoing message |
| Fleet | 24 seats in three buildings, with firmware and scans held |
| Event log | The latest alerts, incidents, releases and deliveries |

## Why it is built this way

- **A seat keeps its scan until the cloud confirms it.** Only an accepted or repeated upload clears the copy on the seat. Limit: the seats are simulated in the same database, so a broken or full seat is not covered.
- **Sending a scan twice counts it once.** Device and sequence number together identify an upload, and the database refuses a second one. Limit: a different scan sent under a used number is ignored too.
- **A retry does not create a second care record.** Some failed calls did save the record before they timed out. Each alert carries one fixed key, and the record is stored once per key. Limit: this needs a care-record system that respects the key. The one here is a stand-in.
- **Bad firmware is rolled back without a person.** A release goes to one test building, and one refused upload there returns it to the old version. Limit: the check sees refused uploads only. Firmware that sends wrong but valid readings would stay.

![The rolled-back firmware release and its incident in the on-call list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bathroom-sensor-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Simulated seats] -->|signed upload| I[Intake checks]
  I --> Q[(Queue table)]
  I --> P[(Image table)]
  Q --> A[Screening rules]
  A --> W[(Warehouse table)]
  A --> O[Alerts to deliver]
  O -->|fixed key, 3 attempts| R[(Care-record stand-in)]
  O --> D[Dead letters]
  D -->|replay| O
```

The tables are all in one PostgreSQL database.

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Uvicorn |
| Data | PostgreSQL 15 through `psycopg`, plain SQL |
| Page | One HTML file, no framework |
| Cloud adapters | `boto3` for S3 and SQS, not connected to the demo |
| Tests | pytest, against a real database |

## Run it

Needs Python 3.11 and an empty PostgreSQL database. Each start deletes and rebuilds the schemas `scanpipe` and `warehouse` in it, and so do the tests.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@localhost:5432/scans
pytest
python -m scanpipe   # http://localhost:8080
```

## Technical details

- **Upload checks:** `POST /api/intake` checks a signature per device, the image checksum and the range of each number. The signature covers the image, not the numbers sent beside it. Set `DEVICE_ROOT_KEY` to replace the demo key.
- **Alert rules:** the thresholds are made up and are not clinical guidance. An alert is not repeated while the same one is open. Once acknowledged, it can come back.
- **Shared state:** there is no sign-in. Visitors share one simulation, which starts over after four simulated days.
- **Watching it run:** counters are at `/metrics`, API pages at `/docs`, and each button that changes something writes one JSON log line.
- **Cloud files:** `infra/main.tf` describes storage, a queue and alarms, and has not been applied. `src/scanpipe/aws.py` is tested against stubs. `snowflake/load.sql` has not been run.
- **Tests:** each failure in the steps above, plus signature, checksum and number cleanup.
- **Not included:** real seats, a real care-record system, sign-in and health-privacy controls.
