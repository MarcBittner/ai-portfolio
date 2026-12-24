# Sizing and cost check for a self-hosted data platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-hosted-data-platform-sizing-advisor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company with a lot of data can run its own analytics platform or pay for a hosted service.
This app sizes the self-run option, compares the monthly cost, and says which of the two to
choose.

**Live demo: [self-hosted-data-platform-sizing-advisor.demo.tanglement.ai](https://self-hosted-data-platform-sizing-advisor.demo.tanglement.ai)**

All data is invented.

![A sizing plan with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-hosted-data-platform-sizing-advisor/docs/main.webp)

## Try it

1. The first case, **Claims data that may not leave the building**, is open. Press **Run it**. It proposes 5 query nodes on premises and self-hosting, at $3,180 a month against $8,160.
2. Press **Send plan to the customer team (simulated)**. Nothing is sent to anyone.
3. Press **Analytics that could stay in the cloud**, then **Run it**. The saving is 6%, so the answer is to stay with the hosted service.
4. Press **A five-person data team**, then **Run it**. Self-hosting costs more, so the answer is the same.
5. Under Bad proposals, press **Put regulated data in the cloud**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Four made-up workloads |
| Workload profile | Data volume, peak concurrent queries, active hours and where the data may live |
| Result | The proposal, the checks, the steps, then approve or reject |
| Bad proposals | Five wrong answers written by hand, to try against the checks |
| Audit | The latest 50 approvals and rejections, cleared by a restart |
| Eval | The offline evaluation and its result |

## How the AI is kept honest

- **Code recomputes the plan.** A proposal whose location, node count, monthly cost, saving or recommendation differs is rejected. The limit: its summary sentence is not checked for being right.
- **On-premises data stays on premises.** For a case marked on-premises only, a proposal to use a cloud account is rejected. The limit: this rests on one field of the case, not on any scan of the data.
- **The plan keeps at least 3 query nodes.** A smaller proposal is rejected. The limit: it counts nodes and tests no failure.
- **Self-hosting needs a 50% saving, after rounding.** When the rounded saving is lower, the computed answer is to stay with the hosted service. The limit: the prices are invented and count no staff time.

![A wrong plan rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-hosted-data-platform-sizing-advisor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> D[Sizing rules in Python]
  A -->|optional| G[Model gateway]
  G --> D
  A --> M[(In-memory runs and audit list)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| State | In memory |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus an offline evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/self-hosted-data-platform-sizing-advisor
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to turn on **Ask the model first**.

## Technical details

- **Price table, invented, per month:** a query node is $420 on premises and $520 in the customer's cloud account. Storage is $9 per TB on premises and $23 in the cloud.
- **Hosted service price:** concurrent queries times active hours times 30 days times $0.9, plus $23 per TB.
- **Sizing:** one node serves 4 concurrent queries, rounded up, with a floor of 3.
- **Plan steps:** fixed sentences with the numbers filled in. The app installs nothing and runs no drill.
- **Tests:** unit tests, and an evaluation that runs each case and each bad proposal.
- **Privacy:** there is no login. All visitors share one audit list. When a gateway is set, **Ask the model first** sends it the case text, with the visitor address the request reports.
- **Known fault:** after 200 runs since a restart, new runs share one number and overwrite each other, so an approval can land on another visitor's case.
