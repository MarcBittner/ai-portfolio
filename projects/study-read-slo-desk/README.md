# Study read SLO desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://study-read-slo-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)
[![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)](https://grafana.com/)

When scans stop reaching the doctors who read them, server charts do not say which hospital is waiting.
This desk shows who is affected, what to do first, whether a release may go out, and what to tell people.

**Live demo: [study-read-slo-desk-demo.tanglement.dev](https://study-read-slo-desk-demo.tanglement.dev)**

All hospitals, incidents and numbers are invented.

![Hospitals, promises and error budgets on one page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-read-slo-desk/docs/main.webp)

## Try it

1. The page opens on **Normal day**. Under **What is happening** choose **Reports to one hospital have stopped**. The headline says 1 of 5 hospitals is affected, with 4 studies delayed and 1 of them urgent.
2. In the table, Mesa County General shows **Stopped** for reports, while its reading columns stay **OK**.
3. Under **Can we ship this?** choose **Viewer: larger image cache** and press **Check release**. The answer is **HOLD**, because an incident is open.
4. Choose **Report delivery: retry and alert when a hospital stops acknowledging** and check again. It is marked as a fix, so it may ship to one hospital first.
5. Under **Tell people** press **Handoff to the Australian team** for a message with the state, next action and budgets.

## What it does

| Part | What it does |
|---|---|
| Who is affected | Each hospital with its three steps, delayed studies and urgent ones |
| What we promise clinicians | Three promises with the failures allowed, spent and left over 28 days |
| Can we ship this? | Judges one of four changes against the promises it could break |
| Tell people | One message for doctors, one for the next team |
| Why one late study at night does not page anyone | A usual burn alert next to this one, on two night cases |

## Why it is built this way

- **The page counts studies, not servers.** Promises are about a study on the list, images on screen and a report sent back. Counts are rounded, so in a failed release the smallest hospital shows as slow with no delayed studies.
- **A release is judged by the promise it can break.** An open incident holds changes that are not fixes, and so does an empty budget. The person asking ticks the box that says it is a fix, and the desk believes them.
- **One late study at night stays quiet.** At low volume, one bad study makes a usual burn alert fire. This one also needs at least 3 bad studies in the hour. With 1 or 2 it stays quiet, so a second alert watches urgent studies that wait more than 5 minutes.
- **Losing AI triage pages nobody.** Studies still arrive and open, in arrival order. The desk calls that degraded and tells doctors to look at emergency studies first. This is a written scenario, not a running triage service.
- **Page and alerts share the same promises.** The Prometheus rules and Grafana dashboard are generated from `domain.py`. The copies in `observability/` are committed, so they need a new run of the script after a change.

![A change on hold while an incident is open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-read-slo-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Promises and scenarios] --> E[Budget and burn rate rules]
  E --> W[Web page]
  E --> G[Release answer]
  D --> R[Alert rules]
  D --> B[Grafana dashboard]
  E --> M[Metrics endpoint]
  M --> P[Prometheus]
  R --> P
  P --> F[Grafana]
  B --> F
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Alerts | Prometheus rules, tested with promtool |
| Dashboard | Grafana, loaded from a JSON file |
| Example service | Kubernetes file with zones, probes and a disruption budget |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn readslo.api:app --port 8080

# Or, with Docker, the desk behind Prometheus and Grafana
docker compose -f observability/docker-compose.yml up --build
```

The first opens at http://localhost:8080, the second shows the Grafana dashboard at http://localhost:3000.

## Technical details

- **Budgets:** a promise's target leaves a small number of failures allowed over 28 days. A burn rate says how many times faster than allowed the failures arrive.
- **Alert rule:** both the last hour and the last 5 minutes must burn faster than 14.4 times, with at least 3 bad studies in the hour.
- **Release answers:** `SHIP`, `SHIP TO ONE HOSPITAL FIRST` or `HOLD`. With 25% of the budget left or less, or for a fix during an incident, the change goes to one hospital first.
- **Data:** the five scenarios are fixed tables, so the same scenario gives the same numbers. The desk does not read a real system.
- **Metrics:** `/metrics` gives counters that grow with time since the start. `SCENARIO` sets which scenario it reports.
- **Alert tests:** `observability/rules.test.yml` runs with promtool, in Docker.
- **Not included:** patient data, sign-in, sending of pages or messages, and history between visits.
