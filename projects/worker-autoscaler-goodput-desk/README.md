# Autoscaling a shared fleet of workers

[![No live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/worker-autoscaler-goodput-desk)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

Several customers share one pool of computers. When one suddenly sends far more work, the
others wait. This app simulates that, shows what each fix costs, and checks a proposed change
before a person approves it.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/worker-autoscaler-goodput-desk)**

The fleet and customers are invented, and the prices are illustrative.

![A burst scenario with its chart and the planner proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/worker-autoscaler-goodput-desk/docs/main.webp)

## Try it

1. Start the app. "Agent burst on a shared pool" is loaded. Press **Ask the advisor** to get a rule planner proposal.
2. Type a name in the approver box and press **Approve** under a proposal. It appears in the audit table.
3. Press **Try an unsafe cost cut**. The check blocks it: a shared container for untrusted code, and too much spot capacity.
4. Pick "Spot reclaim during long tasks", read the retry trace, then press **Draft the postmortem note**.
5. Pick "Demand above quota" and ask again: the planner says no policy meets the target. Then press **Run the offline eval**.

## What it does

| Part | What it does |
|---|---|
| Scenarios | Four fleets with their chart and measures |
| Ask the advisor | A model proposal, if one is configured, beside a rule planner |
| Write a change yourself | Checks a change you type, and simulates it if it passes |
| Approval and audit | A named approval or rejection in a chained log |
| Retry trace | One task's history, with a short note |
| Capacity runway | Weeks until demand reaches the quota |
| Eval | Fixed cases for the checks and the planner |

## How the AI is kept honest

- **Code gates a policy change.** It checks bounds, tenant isolation, spot share, quota and budget, then simulates a change that passes. Operator text does not waive a rule.
- **Approval needs a name and the reviewed version.** The limit: it writes a log entry and does not change the running policy. The name is free text.
- **The note is checked for digits.** A model note with a group of digits that is not in the facts of the run is replaced with a template. Claims in words and some decimals pass.
- **The planner says when it fails.** It reports the groups that still miss their target. It is a local search and can miss a cheaper policy.

![The unsafe change blocked by the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/worker-autoscaler-goodput-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Scenario and policy] --> Q[Queue and autoscaler simulation]
  M[Optional model] -.-> G[Policy check]
  P[Rule planner] --> G
  G --> Q
  Q --> A[Person approves]
  A --> L[Chained log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic |
| Model | An optional chat completions endpoint set by `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/worker-autoscaler-goodput-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m goodput.evaluate
uvicorn goodput.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Simulation:** one second steps with queues, a warm pool, spot reclaim, heartbeat timeout, backoff and checkpoints.
- **What it shows:** meeting the burst target roughly halves goodput, the share of paid time doing useful work. In the reclaim case the planner's policy cuts wasted task time from 5056 to 300 seconds.
- **Eval:** it scores the code, not the model.
- **Data:** the audit log lives in memory and there is no sign-in.
- **Not included:** a real scheduler or cluster. Each scenario is one pool over 15 simulated minutes.
