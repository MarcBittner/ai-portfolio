# Field Autonomy Qualification

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-autonomy-qualification-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tractor that tills with nobody in the cab has to stop for a person. It also must not stop so
often for no reason that the grower gives up on it. This page takes that one feature from the
choice of sensors, through the release limits, to problems found in the field.

**Live demo: [field-autonomy-qualification-demo.tanglement.dev](https://field-autonomy-qualification-demo.tanglement.dev)**

All sensor figures, field hours and issues are invented.

![The release decision for the starting design, condition by condition](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-autonomy-qualification/docs/main.webp)

## Try it

1. Read **2. Release decision**. The starting design may run without an operator in clear daylight only, and each other condition says why not.
2. Press **Compare sensor sets**. Three sensor sets appear with their best speed, frame count and added cost.
3. In the row for cameras, radar and thermal, press **Use this design**. Dust, residue and low sun become **Operator-free**. Night stays **Supervised only**, because it has 18 field hours and needs 40.
4. Under **4. Field issues**, press **Write requirement** beside **FI-34**. The issue becomes a requirement with a test method, and this design passes it.
5. Set **Sensors** to **Stereo cameras + radar** and press **Evaluate design**. The same requirement now fails. Press **Download concept of operations and test plan** for the written plan.

## What it does

| Part | What it does |
|---|---|
| Design under test | Sets the sensors, the speed and how many camera frames confirm a stop |
| Release decision | A verdict for each of five conditions, with the reason |
| Architecture trade study | The best speed and frame count per sensor set at 30 acres an hour or more |
| Field issues | Three field problems, each with a root cause and a requirement |
| Requirements and test plan | Four base requirements, and a plan to download |

## Why it is built this way

- **Verdicts are calculated.** Stop distance, false stops and field hours decide each one, and there is no field to type a status. The limit: a design that tills too slowly is still released. The page says it misses the acre target, but that does not change the verdict.
- **Waiting for more frames has a price.** At 8 mph, going from one frame to six cuts false stops and adds about 1.8 metres to the stop. Both are checked for each condition. The limit: the formula uses one braking rate for dry and wet ground alike.
- **Thin evidence holds a release.** A condition with fewer than 40 field hours is not released, however good its margin. The limit: the hours belong to the condition and not to the design, so changing the sensors does not reset them.
- **A field issue becomes a number and a test method.** The next design is then measured against it. The limit: a failed field requirement is shown and listed in the plan, but it does not change the release decision.

![The sensor trade study above the field issues that wait for a requirement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-autonomy-qualification/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> R[Release verdicts and trade study]
  F --> I[Field issue checks]
  F --> P[Written plan]
  P --> R
  P --> I
  R --> I
  R --> M[Sensor figures and stop distance]
  I --> M
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | Python values in `model.py` and `issues.py`, no database |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/field-autonomy-qualification
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn fieldqual.api:app   # http://localhost:8000
```

## Technical details

- **Stop distance:** reaction time at speed, plus braking, plus a fixed clearance.
- **Trade study:** it tries speeds from 8 to 12 mph and one to six frames. Slower speeds are skipped, because they miss 30 acres an hour. It prefers more released conditions, then more field issues passed, then the larger worst-case margin.
- **Inputs:** speed from 4 to 12 mph and one to six frames. The server refuses other values.
- **State:** the server stores none. Written requirements live in the open page, and a reload clears them.
- **Tests:** they cover the stop distance, the verdicts, the field hours gate, the trade study and the API.
- **Limits:** no real sensor data, no hazard analysis and no sign-in. This is not a safety case, and it claims no compliance with a standard.
