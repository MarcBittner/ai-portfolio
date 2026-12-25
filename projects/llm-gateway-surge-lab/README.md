# AI gateway surge lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-gateway-surge-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One gateway carries all of a company's AI model traffic. Usage jumps ten times while a supplier is
down, and someone has to know what breaks and what a fix would cost. This lab simulates that hour,
lets a model suggest a change and lets code judge it.

**Live demo: [llm-gateway-surge-lab.demo.tanglement.ai](https://llm-gateway-surge-lab.demo.tanglement.ai)**

All suppliers, prices, limits and traffic are invented.

![The gateway under a tenfold surge with a supplier down](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-gateway-surge-lab/docs/main.webp)

## Try it

1. Press **10x agent surge + vendor outage**. On a fresh page you see 5 service targets broken and 40.43% of tokens rejected.
2. Press **Ask the model**. You see its change, the simulator's verdict and which model answered.
3. Press **Use the rule planner (no model)**, then **Approve**. The change is logged and shown as router config.
4. Press **Try a risky change by hand**, then **Approve**. It is refused, with reasons.

## What it does

| Part | What it does |
|---|---|
| Break the gateway | Set surge, agent share, a failed supplier and routing settings, then **Run** |
| Ask for a fix | A change from the model, the rule planner or your risky test, judged by simulation |
| Describe your own what-if | Plain English to a scenario |
| Evaluation | Scores for reading scenarios, planning fixes and blocking unsafe changes |

## How the AI is kept honest

- **The model suggests, the simulator judges.** The valid settings in a suggestion are run through the same simulator as your current ones. The limit: the simulator moves token volume, not single requests.
- **Some unsafe changes are blocked.** Turning fallback off, moving agent traffic to a weaker tier, or growing cost per answered token above 1.6 times blocks approval. The limit: all three compare with your current settings, so what you changed yourself is not flagged, and when nothing is broken beforehand a change that breaks a target can pass.
- **A passing fix need not fix everything.** It must break fewer targets than before when some are broken. The limit: the model's fix can pass with targets still broken, and the page shows the count.

![A model suggestion with its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-gateway-surge-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  API --> S[Simulator]
  API --> P[Planner and guard]
  API --> Q[Scenario reader]
  P --> S
  P --> M[Model gateway, optional]
  Q --> M
  API --> E[Config export and audit]
  API --> V[Evaluation]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| State | In memory, no database |
| Page | One HTML file with its own script |
| Model | A chat gateway you point it at |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8000.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn gwlab.api:app
```

Set `LLM_GATEWAY_URL` to use a model. `python -m gwlab.evaluate` prints the scores and exits 1 when a class drops under its floor.

## Technical details

- **Catalogue.** Six invented suppliers and 50 models in three tiers, each with a price, a delay and a tokens per minute limit.
- **Simulation.** One hour in one minute steps over three kinds of traffic, with caching, routing, rate limits, fallback, queues, rejection and cost by team.
- **Model call.** The model sees the surge, any failed supplier, the current settings, the broken targets and the queue peak. It gets up to three tries, and each retry carries the reasons for the rejection before it. An unusable reply ends the tries.
- **Evaluation.** It scores the offline paths, not the live model. The offline scenario reader misses one of its six cases.
- **Export.** The router config is LiteLLM style and has not been loaded into a running proxy.
- **Privacy.** No sign-in. The audit list is shared by visitors, and the visitor address goes to the gateway in a header.
- **Tests.** Run `pytest` for the simulator, the planner, the reader, the export and some of the web routes.
