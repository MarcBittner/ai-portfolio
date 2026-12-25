# Hosting Fleet Health Watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hosting-fleet-health-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People between hosting support and engineering need to see a sick server early and explain it.
This app watches twelve servers for an hour and turns an alert into evidence, next commands and a draft update.

**Live demo: [hosting-fleet-health-watch.demo.tanglement.ai](https://hosting-fleet-health-watch.demo.tanglement.ai)**

All servers and measurements are invented, with faults planted on purpose.

![The fleet table with its alerts and the investigation of one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosting-fleet-health-watch/docs/main.webp)

## Try it

1. Drag the clock under **Time** to minute 45. The server web-07 shows warnings before a limit is crossed, and cache-01 and db-02 show warnings too. A short CPU spike on web-03 raises no alert.
2. Drag the clock to minute 59. The alerts for web-07 and cache-01 are now critical, and db-02 has a disk forecast.
3. Under **Alerts**, click a web-07 alert. Read the probable cause, the evidence, the commands to run and the status update draft.
4. Click the db-02 and cache-01 alerts to compare, then click a server row to see its chart.

## What it does

| Part of the page | What it does |
|---|---|
| Time | Sets which minute of the hour you are looking at |
| Fleet | Shows eight web, two database and two cache servers with their status |
| Alerts | Lists limit breaches, drift from the usual level and disk forecasts |
| Investigation | Gives a probable cause, evidence, commands, an action, the customer effect and a draft update |

## Why it is built this way

- **Each server is compared with itself.** A warning starts when a value stays far above that server's first 20 minutes for five minutes, unless it has already breached its limit. The limit: this assumes those minutes were healthy, and CPU, load, database threads, disk and evictions are not checked this way.
- **A single spike does not alert on a limit.** A breach needs three minutes in a row at or over the limit. The limit: once raised, it stays for the rest of the hour even if the value falls back.
- **Causes come from fixed rules.** No model is used, and each cause and command list is written in the code. The limit: only the listed patterns are recognized, and the draft update copies internal advice, so edit it before sending.

![The disk and cache investigation beside the fleet table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosting-fleet-health-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded hour of metrics] --> D[Checks in detect.py]
  D --> A[Alerts]
  A --> I[Rules in investigate.py]
  A --> P[Page]
  I --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | No database: a fixed seed, held in memory |
| Screen | One HTML page with its own script and SVG charts |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn hfw.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** `fleet.py` builds one sample a minute and plants a web worker pile-up, a filling database disk with rising threads, a cache that fills up and one harmless spike.
- **Addresses:** `GET /health`, `/api/fleet`, `/api/server/{sid}` and `/api/investigate`.
- **Privacy:** there is no sign-in and no real data. The page only reads.
- **Limits:** commands are suggestions that the app does not run. While the chosen alert still exists, its investigation text does not refresh when you move the clock.
- **Tests:** they cover early warnings, the ignored spike, the quiet start, the forecast and the worker pool cause.
- **Not included:** real monitoring agents, storage, paging or sending updates.
