# Demand Forecast Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://demand-forecast-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-4B8BBE)

A fresh food distributor orders stock from a 14 day demand forecast. Too high and food is
thrown away, too low and sales are lost. This app trains candidate models, scores them in
money and deploys a new one after a person approves it.

**Live demo: [demand-forecast-release-gate.demo.tanglement.ai](https://demand-forecast-release-gate.demo.tanglement.ai)**

The distributor, products and orders are invented.

![Three candidate models backtested and one waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demand-forecast-release-gate/docs/main.webp)

## Try it

Press **Reset demo** first, because visitors share one server.

1. Set **Order export** to **Broken export** and press **Run pipeline**. It stops at the data checks.
2. Set it to **Latest export** and press **Run pipeline**. A new version, v2, waits for approval.
3. Press **Approve and deploy**. **Live endpoint** now shows v2.
4. Leave **Market** on **Demand shift** and press **Advance 8 weeks**. A drift alarm lists products whose demand moved more than 20 percent.
5. Press **Run pipeline**, **Approve and deploy**, then **Advance 8 weeks**. The alarm is gone. **Roll back endpoint** puts v2 back.

## What it does

One screen, with these parts:

- **Live endpoint:** the serving version, its backtest cost, its cost on new orders and any drift alarm.
- **Training pipeline:** data checks, features, three candidate models, backtest and release gate.
- **Model registry:** versions, their status and the approval button.
- **New orders arrive:** moves time on, rolls back and charts a product's orders against the forecast.

## Why it is built this way

- **Models are ranked in money.** The score is the cost of wasted units plus missed sales. The limit: the unit costs are invented and fixed in code.
- **The backtest does not see the days it scores.** It trains on earlier days, and demand inputs are at least 14 days old. The limit: promotions and prices for the scored days are taken as known.
- **A cheaper model still waits for a person.** It must be 3 percent cheaper with no product more than 10 percent worse. The limit: the approval is a button with no sign-in.
- **Drift is judged on unseen days.** Cost on up to 28 new days is compared with the backtest promise. The limit: the alarm waits until that ratio passes 1.25.

![A drift alarm after demand shifted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demand-forecast-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[Data checks]
  C -->|pass| F[Features] --> T[Train] --> S[Backtest] --> G[Release gate]
  G -->|pass| R[(Registry in memory)]
  R -->|approved| E[Endpoint]
  E --> M[Drift monitor]
  M --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Models | LightGBM, a ridge regression in NumPy and a weekday average |
| Store | None, state is lost on restart |
| Page | One static HTML file |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later. On Linux, LightGBM also needs the `libgomp1` package.

```bash
cd projects/demand-forecast-release-gate
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn forecastgate.app:app --port 8080
```

## Technical details

- **Candidates:** ridge regression, LightGBM for average demand and LightGBM for a higher quantile, since a shortage costs more than a spoiled unit.
- **Gate:** only the cheapest candidate is tested against the two limits.
- **Comparison:** once a trained model is serving with fewer than 14 unseen days, the gate scores its method refitted on each fold, not the deployed model itself.
- **API:** `POST /invocations` with `{"product": 0}` returns a forecast.
- **Pipeline definition:** `/api/pipeline-definition` writes an outline of the steps as JSON. It has not been run, and the scripts it names do not exist.
- **Shared state:** one registry and endpoint for all visitors. After three advances the sample data ends.
- **Not included:** generative AI, sign-in, stored model files.
