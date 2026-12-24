# Write-Path Cutover and Model Shadow Run

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://writepath-cutover-ml-shadow.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company with large live customers wants to rebuild its invoice system while it keeps
running. This app simulates that change: moving writes to a new service in stages, and
testing a model beside the old rules before letting it decide.

**Live demo: [writepath-cutover-ml-shadow.demo.tanglement.ai](https://writepath-cutover-ml-shadow.demo.tanglement.ai)**

All invoices, services and squads are invented, and no real database is touched.

![Three cards for the cutover, the model test and the squad check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/writepath-cutover-ml-shadow/docs/main.webp)

## Try it

1. Press **Cut over, clean service**. A table shows four stages, from shadow to full traffic, each with no mismatches.
2. Press **Cut over, service has a rounding bug**. The run stops at the canary stage and reports a rollback to the old write path.
3. Press **Run on normal traffic**. The model is more accurate than the rules, all four gates pass, and the decision is to promote it.
4. Press **Run after a fuel-surcharge shift (drift)**. The model is still more accurate, but the drift gate fails and the rules keep deciding.
5. Press **Check the three squads**. Each squad gets a score out of seven and a list of what it is missing.

## What it does

| Part | What happens |
|---|---|
| Staged cutover | Writes each invented invoice to an old and a new store, compares the amounts and stops if too many differ |
| Shadow run | Scores invoices with the rules and with a model, then applies four gates |
| Squad check | Compares each squad's declared list with a shared list of seven items |

The seven items are a health endpoint, structured logs, a service level objective with an alert, trace propagation, a CI pipeline, canary deploys and contract tests.

## How the AI is kept honest

- **The model has to be more accurate than the rules.** The gate compares the gain with 0.02. Both score the same 1,500 invoices against a known answer. The limit: the answers come from the program that made the invoices, so this says nothing about real ones.
- **Input past the drift limit holds the model back.** The population stability index (PSI) measures how far each input has moved from the training data. The gate fails when the largest value, rounded to three decimals, is over 0.2. In the demo the model is held although it still beats the rules.
- **A slow model fails its gate.** The average scoring time must be at most 500 microseconds per invoice. The limit: it is timed inside one process, with no network call.
- **A rounding bug stops the rollout early.** A stage with more than 0.2% mismatches ends the run. The limit: the bug is planted by the simulation, and the traffic percentages are labels; each stage that runs gets 500 writes.

The fourth gate compares cost, using two fixed prices written in the code, so it passes on each run. The "customer errors" column is also fixed at zero; the app does not measure it.

![Model and rules compared after the fuel shift, with the four gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/writepath-cutover-ml-shadow/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[Staged cutover]
  A --> S[Shadow run and gates]
  A --> T[Squad check]
  S --> M[Seeded invoices, rules and model]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Uvicorn, Pydantic |
| Model | Logistic regression written in plain Python |
| Page | One HTML file with its own script |
| Data | In memory only |
| Tests | pytest, and Ruff for lint |

## Run it

Needs Python 3.11 or newer. The last command serves the page on port 8000.

```bash
pip install -e ".[dev]"
pytest
uvicorn cutover.api:app --port 8000
```

## Technical details

- **Model:** trained on 3,000 seeded invoices at the first run, using five inputs: rate ratio, weight gap, accessorial count, duplicate score and fuel index.
- **Routes:** the page at `GET /`, then `GET /health`, `POST /api/cutover`, `POST /api/shadow`, `GET /api/standards` and `POST /api/standards/check`. FastAPI adds its usual documentation pages.
- **Input range:** the shadow route refuses a fuel shift below -1 or above 3.
- **Privacy:** the page has no sign-in and asks for no personal details.
- **Squad check:** it reads true or false values that are declared in the code or sent to the route. It does not inspect a running service.
- **Repeat results:** the data is seeded, so scores and mismatch counts repeat. Scoring times change from run to run.
- **Not included:** a database, a real migration, real traffic splitting and saved results.
