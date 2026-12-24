# Vehicle Software Issue Closure

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vehicle-software-issue-closure-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A quality engineer has to say whether a new powertrain software package can be released to a
vehicle. This page shows which software issues still block it, whether the test evidence closes
them, and what risk would ship with the car.

**Live demo: [vehicle-software-issue-closure-demo.tanglement.dev](https://vehicle-software-issue-closure-demo.tanglement.dev)**

The vehicle programme, the issues and the test runs are invented.

![Release readiness on hold, with the issues that block it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vehicle-software-issue-closure/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top box reads **Hold** and names two issues that block the release.
2. Press **PWT-104** in the issue table, then **Request closure**. It is refused: the passing run was on an older build, and one regression check has not been run.
3. Under **Test validation request**, enter 45 for **Torque gap** and 10 for **Peak jerk**, and press **Add run**. The form is already set to the build being released.
4. Next to **Launch control start** press **Mark passed**, then **Request closure**. The issue is closed.
5. Press **CAL-117**, type a sentence in **Known limitation statement** and press **Accept as known limitation**. The top box changes to **Release with known limitations**.

## What it does

| Part | What it does |
|---|---|
| Release readiness | The verdict, what blocks it, accepted limitations and minor open issues |
| Software and controls issues | Four issues with severity, owner, stage and gaps to closure |
| Test validation request | The limits a run has to meet, the runs so far and a form for a new one |
| Regression checks | Other functions that have to still work |
| Closure | What is missing, and the request to close |

## Why it is built this way

- **A test run counts only on the build being released.** Older runs stay visible and are marked, but do not close an issue. The latest run on the right build decides. The limit: a bench run counts as much as a run in the vehicle.
- **A refused closure lists what is missing.** The server looks for a symptom, a way to reproduce it, an owner, a root cause, a corrective action, test limits, a passing run and passed regression checks. S1 and S2 issues need a containment as well. The limit: it sees that a root cause is written down, not that it is right.
- **Serious issues have to be fixed.** S1 and S2 issues are refused as known limitations, and milder ones need a containment first. The limit: this relies on the severity being right. An S4 issue does not block the release, even with no owner.
- **The verdict is worked out from the issues.** There is no call to set it. The limit: runs and **Mark passed** are typed in by a person, and nobody signs them.

![A refused closure, listing the missing evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vehicle-software-issue-closure/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page and script] --> F[FastAPI routes]
  F --> R[Rules: gaps, limitation, readiness]
  F --> M[(Issues in memory, behind one lock)]
  D[Sample issues] --> M
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | Python lists in memory, no database |
| Page | HTML, CSS and plain JavaScript, no build step |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/vehicle-software-issue-closure
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m swquality   # http://localhost:8080
```

## Technical details

- **Rules:** plain functions in `rules.py`. The sample programme is in `data.py`, with a fixed date for today.
- **State:** visitors share it. It returns to the sample on restart or reset.
- **API:** the routes are listed at `/docs`. A run has to give one value for each limit, and an issue holds up to 30 runs.
- **Tests:** they cover the older build refusal, the path above, a run outside the limits, the severity rule and incomplete runs.
- **Limits:** no sign-in, no storage, and no link to an issue tracker, a test bench or vehicle logs. Issues cannot be added or edited on the page.
