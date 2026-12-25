# A stream processing desk for teams that share a platform

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When several teams share one data platform, a crashed worker can lose counts and one team's
burst can slow the others. This app shows both with invented events and traffic, and
reviews a new team's infrastructure change.

No live demo runs at present, so run it on your own machine with the commands below.

All events, teams and workloads are invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-stream-platform-desk/docs/main.webp)

## Try it

Start the app (see Run it) and open http://127.0.0.1:8081.

1. Press **1 · Crash a job mid-window**. A table compares three recovery policies against a run with no crash. The checkpointed one matches it.
2. Press **2 · Noisy neighbour and alerts**. With one shared queue the burst pages all the teams. With reserved slots it pages the team that sent it.
3. Press **3 · What ML and product read, and is Flink right?** You see two views from the same closed windows and a table that picks a tool for each workload.
4. Press **4 · Review the Terraform change**. The risky sample is blocked, with a fix for each finding.
5. Press **Review the complete change**. The second sample is approved.

## What it does

| Part of the page | What it does |
|---|---|
| Worker crash | Windows correct, wrong, missing or duplicated after each recovery policy, and the watermark |
| One tenant's burst | Lag and alerts for a shared queue and for reserved quotas |
| Serving and tool choice | Model features, a product dashboard and a rule table about Flink |
| Terraform review | Checks a sample or pasted text against a short list of rules |

## Why it is built this way

- **Recovery is compared with a run that did not crash.** Each policy's output rows are matched to that run by seller and window. The limit: the job and its crash are simulated in one process, not on Flink.
- **Reserved slots contain a burst.** Each team is served up to its own share first, and spare slots go to the oldest backlog. The limit: in the sample the bursting team then falls further behind than in the shared queue.
- **A page needs both windows burning.** The short and the long window must each pass the paging rate. The limit: time and traffic are simulated.
- **The Terraform review is text rules.** It matches patterns in the pasted text. The limit: it is not a plan, so a setting left out can pass, a comment can satisfy a rule, and some inputs cause an error.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-stream-platform-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Seeded bid stream] --> E[Windows and watermark] --> C[Crash and recovery] --> R[Compare with baseline]
  E --> V[Feature rows and dashboard]
  T[Tenant arrivals] --> Q[Shared queue or quotas] --> A[Burn rate alerts]
  W[Workload facts] --> D[Tool rules]
  X[Pasted change] --> K[Review rules]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Seeded generator in Python |
| Tests | pytest, with a ruff lint first |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8081.

```bash
cd projects/multi-tenant-stream-platform-desk
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **Windows:** fixed length windows keyed by seller. A job counts an event behind its watermark window as late. A job restarted without a checkpoint has no watermark yet.
- **Checkpoints:** state, watermark, late count, read position and output length are saved at intervals, and output is cut back to the saved length on recovery.
- **Data:** the stream comes from a fixed seed, so a run gives the same result again.
- **Alerts:** the objective, window lengths and paging rate are in `ops.py`.
- **Privacy:** pasted Terraform is read on the server and not saved.
- **Not included:** no Kafka, no Flink, no cloud account, no sign-in and no model.
