# A shared stream platform for several teams, modelled

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When several teams run live data jobs on one platform, a crash or one noisy team can spoil
everyone's results. This app shows, on a small model you can run, how checkpoints, per-team
limits and a check of each team's settings guard against that.

All teams, events and settings are invented.

![A crash run compared with a run with no crash](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multitenant-stream-platform/docs/main.webp)

## Try it

Start it with the commands under Run it, then open http://127.0.0.1:8040.

1. On **Recovery**, press **Run**. A job is stopped at event 230 and restored from its last checkpoint. The results match a run with no crash, and 30 events are replayed.
2. Set **Checkpoint every** to 150 and press **Run**. Now 80 events are replayed, and the results still match.
3. On **Tenants and SLOs**, press **Run**: only the bursting tenant pages. Clear **Per-tenant quotas** and press **Run**: all three page.
4. On **Terraform review**, press **Plan**. It is blocked. For the ml-features tenant, set the slots to 12 and the checkpoint interval to 60, add `alarm = true`, and plan again. It is allowed.
5. On **Flink or not**, tick the boxes for state, event time and exactly-once results, then press **Decide**. Tick only the simple filter and hourly boxes to get the opposite answer.

## Screens

| Screen | What it does |
|---|---|
| Recovery | Runs the same events with and without a crash and compares them |
| Tenants and SLOs | Simulates a burst with a shared queue or with per-tenant quotas, with an incident timeline |
| Terraform review | Reads a tenant manifest and reports problems before it is applied |
| Flink or not | Turns seven yes or no traits into a verdict, with a reason for each rule that fires |

## Why it is built this way

- **A crash does not change the answer.** The job saves its state and position together, replays from there, and writes each window under one key. This holds in this single-process model, where the checkpoint is a copy in memory.
- **A quota keeps a burst local.** Each tenant has a reserved share and can use what is spare. A large burst delays the tenant that sends it.
- **An error blocks the apply.** A missing or slow checkpoint, a missing alarm, no slots or too many slots are errors. A heap state backend only warns. A commented-out setting still counts as set. A text with no tenant blocks at all is allowed.
- **Fixed rules give the Flink verdict.** Reasons for and against are counted from your ticks. No model is involved anywhere in the app.

![The manifest review blocking the sample](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multitenant-stream-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> E[Event engine and checkpoints]
  A --> S[Capacity simulation]
  A --> P[Manifest review]
  A --> F[Flink rules]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | Events made from a seed, held in memory |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/multitenant-stream-platform
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **Windows:** 10 seconds of event time, with a watermark 5 seconds behind the newest event. An event for a window that has already closed is dropped and counted.
- **Simulation:** 60 ticks, with room for at most 150 events a tick. The target is 99% of events within 3 ticks, and a burn rate of 2 or more pages.
- **Manifest reader:** it finds tenant blocks with regular expressions. It is not a Terraform parser, and an interval written as text such as 5m makes it fail.
- **Limits:** this is not Flink, a message broker or a cloud account. One partition per run.
- **Not included:** sign-in and saved data.
