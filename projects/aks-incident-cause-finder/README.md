# Incident Cause Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aks-incident-cause-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An on-call engineer is told something is broken and has to find out why. This app takes three
incidents on a money transfer platform on Kubernetes, tests likely causes against the data, and
drafts the write-up afterwards.

**Live demo: [aks-incident-cause-finder.demo.tanglement.ai](https://aks-incident-cause-finder.demo.tanglement.ai)**

All services, traffic, logs and deploys are invented.

![The on-call queue and the cause of the first incident](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aks-incident-cause-finder/docs/main.webp)

## Try it

The demo may sleep when idle. Give it a few seconds to start.

1. The page opens on **Transfers are failing**. The cause is a bad deploy: the new version fails 17.9% of requests and the old one 0.04%.
2. Press **Log Analytics bill jumped**. A logging change is the cause: log volume is 8.1x normal and one debug message is the increase.
3. Press **Replay with the fix**. A table shows extra log data falling from 4.53 GB to 0, and a green line appears on the charts.
4. Press **Draft postmortem**. You get a timeline, evidence, causes ruled out and actions with owners. Change **Log price per GB, USD** and press it again to reprice.
5. Press **Quotes are slow**. Load is the cause. Another service was deployed around that time, and it does not count against this one.

## What it does

| Part | What it does |
|---|---|
| On-call queue | The three incidents, each with its first alert and when it fired |
| What the service did | Charts of errors, latency, log volume and traffic, plus the changes |
| Causes tested | Each cause with its checks, what was seen and an Azure Monitor query |
| Lasting fix | A proposed change, a Terraform alert rule and a replay of the window with the fix |
| Postmortem | A draft built from the findings, with a log price you can set |

## Why it is built this way

- **A cause is named only when its checks all pass.** If two causes pass, or none does, the page says no single cause is supported.
- **The analyzer is not told which fault was injected.** It reads the telemetry and the list of changes. The invented faults are built to be found, so this shows the logic works here, not on a real system.
- **Log volume has its own alert.** A debug setting can raise the bill while requests stay healthy, so an error alert would not fire on this data.
- **The rules are plain code, not a language model.** You can read why each cause was kept or dropped.

![The log bill incident with its checks and charts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aks-incident-cause-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[telemetry.py: invented 4 hours] --> A[analyze.py: alerts and causes]
  A --> R[remedy.py: fix and postmortem]
  A --> F[FastAPI]
  R --> F --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One static page with SVG charts |
| Data | Generated from fixed seeds, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aks-incident-cause-finder
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn cause_finder.api:app     # http://127.0.0.1:8000
```

## Technical details

- **Alerts:** error budget burn above 14.4 over both 5 and 60 minutes against a 99.9% target, p95 latency over twice normal for 5 minutes, and log ingestion over twice normal over 15 minutes.
- **Causes tested:** bad deploy, logging change, load, and a slow dependency.
- **Data:** four hours of per-minute figures for four services.
- **Tests:** the right cause on 25 seeds for each incident, quiet on healthy services, the replayed fix and the API.
- **Privacy:** the page sends the incident you pick and the log price you type.
- **Not included:** a connection to a real cloud account or cluster. The queries and Terraform are text that has not been run or applied, and the replay is a simulation.
