# AKS Agent Operations Desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running AI agents on Kubernetes (Azure's AKS) needs to know which ones are unreliable,
what is getting worse, and what must be patched or rotated by when. This app shows all three
on one page.

This demo has no live address now. Run it with the commands below.

All workloads, readings, vulnerabilities and secrets are invented.

![The main screen of the app](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aks-agent-ops-hygiene-desk/docs/main.webp)

## Try it

1. Run the app, open it, and stay on **1 Reliability**. The worst workload is first. summarizer-agent is red with a score of 48, a burn rate of 2.67x and two failed or rolled back deploys.
2. Read the next row. scheduler-agent burns little of its error budget, but has one replica, no disruption budget, no probes and no rollback revision.
3. Press **2 Observability**. You see warnings for rising errors, rising latency and high memory on summarizer-agent, and a token quota that is about 30 days away.
4. Press **3 Hygiene** and drag **Days from now** to 30. Overdue CVEs go from 2 to 4 and overdue secrets from 1 to 3, and the plan grows.

## Screens

| Screen | What it does |
|---|---|
| Reliability | Scores each workload and lists why it might not recover |
| Observability | Lists early warnings with a suggested action and a log query, plus token use |
| Hygiene | A dated plan for vulnerabilities, secrets and maintenance, with a time slider |

## Why it is built this way

- **One score ranks the workloads.** It starts at 100 and takes away points for error budget burn, 10 for each recovery gap, and a share of failed deploys. Under 65 is red. The weights are choices made here, not measured risk.
- **Most warnings come from trends.** A line is fitted through 14 daily points for errors, latency and tokens; the memory warning is one reading against a fixed limit. Each says why it matters and what to do. The log queries are shown, not run.
- **Deadlines turn findings into dates.** A critical vulnerability has 7 days, high 30, medium 90 and low 180. Secrets have their own maximum age. The plan puts overdue items first, then those due soon. It assumes nothing gets done as the slider moves.
- **No model is used.** The state is fixed and the daily series use a seed, so the same data gives the same answer. It reads no real cluster.

![The app after some of the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aks-agent-ops-hygiene-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[reliability.py]
  A --> O[observability.py]
  A --> H[hygiene.py]
  F[fleet.py: invented state and series] --> R
  F --> O
  F --> H
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page |
| Data | Fixed invented state in the code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aks-agent-ops-hygiene-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn opsdesk.api:app --port 8080
```

## Technical details

- **Data:** five workloads, six vulnerabilities, four secrets, four maintenance items and a list of dependencies behind.
- **Burn rate:** the 7-day average error percent divided by the error budget, which is 100 minus the target.
- **Recovery gaps:** fewer than two replicas, no disruption budget, no probes, no rollback revision, or memory at 85 percent of the limit or more.
- **Due soon:** 7 days for vulnerabilities and maintenance, 14 days for secrets.
- **Endpoints:** `/health`, `/api/reliability`, `/api/observability`, `/api/hygiene?day=N` for 0 to 120, and `/api/workloads/{id}`.
- **Privacy:** the app stores nothing that a visitor sends.
- **Not included:** cluster access, alerting, or any change to a workload.
