# Research LLM ops desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-llm-ops-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Analysts who rely on an AI research tool every day need answers that arrive in time, are right, and do
not cost more than they should. This app lets an operator try changes against those three, on a
simulated model layer.

**Live demo: [research-llm-ops-desk-demo.tanglement.ai](https://research-llm-ops-desk-demo.tanglement.ai)**

All data is invented. Queries, prices and results are made up or simulated, and no model is called.

![Load simulation and quality gate for a model layer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-llm-ops-desk/docs/main.webp)

## Try it

1. Press **Morning spike, no degradation modes**. Most requests miss the 8 s budget.
2. Press **Morning spike, degradation modes on**. All 400 requests now finish within it, mostly on the smaller models.
3. Press "Gate: Easy queries (difficulty < 0.30) to the small model". The gate passes, and the online experiment below it still reports a significant drop.
4. Press "Gate: Most queries (difficulty < 0.85) to the small model". The gate fails on accuracy.
5. Under self-hosting, press **Calculate**, then set **Million tokens/month** to 300 and press it again. The verdict changes from self-hosting to staying on the API.

## What it does

The app is one page with four parts.

| Part | What it does |
|---|---|
| Keep the model layer reliable | Four load scenarios through one queue, with latency percentiles and counts of what requests fell back to |
| Judge a change by outcomes | Accuracy, stated confidence and cost of a routing change against the frontier model, then an online readout |
| Control cost and routing | Monthly cost for each workload under three routing choices, with caching and batching applied |
| Self-host or stay on the API | GPU and API figures in; monthly costs, break-even and a verdict out |

## Why it is built this way

- **A spike should shorten answers, not stretch the queue.** With degradation on, a request that has waited too long skips the frontier model, and longer waits lead to a cached answer or shedding. In the built-in scenarios only the first of these happens.
- **Replies are checked for shape.** A reply must be JSON with the keys answer, sources and confidence, with sources as a list. A bad one is retried once on the same tier before the next is tried. If the last tier also fails, the request is still counted as served.
- **A change is gated on three numbers.** Accuracy may drop by at most 0.03, calibration error on the held-out half must be 0.10 or less, and cost must fall by 10% (waived for the baseline). Outcomes are simulated, not labelled by people.
- **The online readout is a second opinion.** It simulates 4,000 sessions split between the two setups and flags a significant drop. It does not change the gate result.

![A routing change checked for accuracy, calibration and saving](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-llm-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[reliability.py: queue simulation]
  A --> E[evals.py: gate and online readout]
  A --> C[cost.py: cost and self-hosting]
  R --> M[models.py: simulated tiers]
  E --> M
  C --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Data | In the code, with fixed seeds |
| Model | None; three simulated tiers |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The app is then at http://127.0.0.1:8057.

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **Load:** 400 requests, 12 at a time, 8 s budget. The tiers are a frontier model, a small one and a self-hosted one, with made-up prices and speeds.
- **Fallback:** with degradation on, a request that has waited a quarter of the budget skips the frontier tier. In the outage scenario it fails part way through and requests move to the next tier.
- **Gate data:** 300 generated queries in four workloads. Calibration is fitted on the first 150 and measured on the other 150.
- **Cost:** scaled to 600,000 queries a month. Batching halves the price of two workloads, and a simulated cache removes some calls.
- **Self-hosting:** GPU hours are paid whether used or not. Volume above capacity goes to the API.
- **API:** `GET /health`, `/api/scenarios`, `/api/reliability/{scenario}`, `/api/eval/{candidate}`, `/api/cost/{candidate}` and `/api/selfhost`.
- **Privacy:** there is no database and no sign-in.
- **Not included:** real model calls, measured prices and live traffic.
