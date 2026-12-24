# Sensor Telemetry Platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sensor-telemetry-platform-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Weather and soil stations in the field send readings over poor connections, so data arrives late,
twice or broken. This app takes in such data, keeps the good readings apart from the bad, and shows
who may see what. It also reviews changes to the cloud setup behind it.

**Live demo: [sensor-telemetry-platform-demo.tanglement.ai](https://sensor-telemetry-platform-demo.tanglement.ai)**

All stations, readings, partners and cloud settings are invented. Changes to the cloud setup are simulated.

![Intake results for a fleet of field stations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sensor-telemetry-platform/docs/main.webp)

## Try it

1. Press **1. Ingest a day of field traffic**. The page takes in 5,781 events from 24 stations. It shows how many were accepted, dropped as repeats, or set aside with a reason.
2. Press **2. Query the time series**. A chart shows ten days of one gas at one station, drawn at every third hour. Set **Role** to **partner** and press **Query**: the hourly view is refused.
3. Press **3. Access, retention and audit**. The app tries to delete old readings as an analyst, which is refused, and then as an admin, which works. Both show in the audit log.
4. Press **4. Review the AWS platform**. The most direct fix for the open data service is refused, because it would lock out three partners. A gentler version passes and is applied.
5. Press **5. Gate a release plan in CI/CD**. One release is held, with the line and rule for each problem. The corrected release passes.

## What it does

| Part | What it does |
|---|---|
| Fleet telemetry ingestion | Checks events, drops repeats and sets bad ones aside with the reason |
| Time-series query | Shows one measure at one station as raw, hourly or daily values |
| Retention, access and audit | Previews and applies deletion of old data, and logs who asked for what |
| Terraform | Lists weak points in an invented cloud setup, with a proposed change for each |
| Release plan gate | Checks the text of a release plan against nine rules |

## How the AI is kept honest

- **The model only explains.** Rules find the problems and decide what is blocked. The model gets the finished facts and rewrites them as a short note. The rules match text patterns, so a risky line they have no pattern for passes.
- **A note with a number that is not in the facts is dropped.** The rule-based note takes its place, and the page says so. The check skips single digits and numbers written as words, so "9 dollars" gets through.
- **A blocked change cannot be approved.** The server checks the effect again when someone approves, and once more when the change is applied. The effects are worked out from an invented setup, not measured on a real one.
- **A repeated event is stored once.** Station and sequence number identify an event. If a station reuses a number for a new reading, that reading is dropped as a repeat.
- **The app works without a model.** With none set, the checkbox is off and the notes come from the rules.

![The audit log above the open findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sensor-telemetry-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Simulated stations] --> I[Event checks]
  I --> S[(Readings in memory)]
  I --> Q[Events set aside]
  S --> A[Query by role]
  P[Cloud setup and release plans] --> R[Rules]
  R --> B[Browser page]
  R -->|facts, optional| M[Model gateway]
  M --> N[Number check] --> B
  A --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | In memory, no database |
| AI | A language model behind the address in `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
export LLM_GATEWAY_URL=...   # optional, address of a model gateway
uvicorn sensor_platform.api:app --port 8080
```

Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Roles are a demonstration:** the browser says which role it has, and there is no sign-in. A partner sees daily values under a made-up station code, but the fleet call gives out the list that links codes to stations.
- **Privacy:** with a model set, the facts of a change or release plan and the visitor's network address go to the gateway.
- **Storage:** each browser tab has its own data in memory. The server keeps 8 of these sets and drops the one unused for longest.
- **Varying counts:** the simulated light sensor can read below zero near sunrise and sunset. Those events are set aside, so the number changes with the time of day.
- **Tests:** there are 23. One expects exactly 5 events to be set aside, so it fails at some times of day. It failed when this page was written, and the other 22 passed.
- **Limits:** a batch holds up to 6,000 events. Events more than 7 days older than the arrival time the sender gives, or more than 5 minutes ahead of it, are set aside. A failed delivery is tried 3 times, though only the tests can make one fail.
- **Not included:** real stations, a real cloud account, user accounts and lasting storage.
