# Live Migration Regression Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-migration-regression-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that move running virtual machines between servers can corrupt memory or pause them too
long, and it often shows up late. This app tests a small model of the move across several kernel
builds and drafts a note on what to fix.

**Live demo: [live-migration-regression-lab-demo.tanglement.dev](https://live-migration-regression-lab-demo.tanglement.dev)**

The workloads, and the behaviour and timing given to each kernel build, are invented. Nothing here measures real hardware.

![The build matrix with a failing ordering below it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-migration-regression-lab/docs/main.webp)

## Try it

1. Press **Run the matrix**. A table lists five kernel builds against two memory race cases. Each cell says how many orderings corrupt memory, and each build gets PASS or FAIL.
2. Press **show reproducer** in the first failing cell. A table walks one failing ordering step by step. It ends with the source and destination pages disagreeing.
3. In section 2, leave the database workload and the RHEL 8.4 build, then press **Measure 400 migrations**. You see p50, p99 and p99.9 pause times against the 300 ms limit.
4. Pick mainline 6.6 as the build and press **Measure 400 migrations** again. The pause times drop sharply.
5. Press **Write the design note**. It drafts a note for the selected build, workload and race case.

## What it does

| Part | What it does |
|---|---|
| Build matrix | Runs both race cases on each of the five builds and marks the build PASS or FAIL |
| Reproducer | Shows one failing ordering with the page values after each step |
| Downtime run | Simulates 400 moves and reports pause percentiles, the share that miss the limit and the phase that grows in the slowest ones |
| Design note | Fills six headings: problem, evidence, correctness finding, proposal, validation plan and risks |

## Why it is built this way

- **Each ordering is tried, not sampled.** The code lists all ways to interleave the migration steps with the guest or device steps and runs each one. The limit: each case is a handful of hand-written steps, not real kernel code.
- **A build is judged case by case.** The table shows which race each build still fails. The limit: there are two cases, so PASS means passing those two.
- **The slow tail is compared with the typical move.** The slowest 1% of runs are set against the faster half, and the phase whose share of the pause grows most is named with a code path. The limit: that path is fixed text for each of four phases.
- **Runs repeat.** The random jitter is seeded from the workload and the build, so the same choice gives the same numbers. The limit: they change if the constants or the code change.

![Downtime percentiles and the design note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-migration-regression-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  API --> R[Race search]
  API --> P[Downtime model]
  API --> N[Design note writer]
  B[Build constants] --> R
  B --> P
  R --> N
  P --> N
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Page | One HTML file with its own script |
| Storage | None; results are computed per request |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8000.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn migrationlab.api:app --port 8000
```

## Technical details

- **Privacy.** The app takes no personal data and makes no outside calls from its server code. There are no model calls.
- **Race cases.** One clears the dirty log after copying the page, so a guest write can be lost. The other lets a device keep writing after the last copy because it was not stopped first.
- **Downtime model.** Each move copies memory in rounds until the rest fits the limit or the model gives up. The pause adds the last copy, the dirty-bit sync, device state save and any lock stall. Sync cost grows with guest memory size on every build, at a much lower rate with the dirty ring.
- **Data.** Three workloads and five builds, all as constants in the code.
- **Tests.** Run `pytest` for ordering counts, build verdicts, repeatability, percentile order and most web routes. Lint runs with ruff.
- **Not included.** No real migration, kernel or hypervisor runs. The Risks text in the design note speaks of calibration runs; the code has none.
