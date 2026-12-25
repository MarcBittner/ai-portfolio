# Serverless GPU console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://serverless-gpu-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Teams that rent graphics processors by the second pay for idle time or make users
wait while one starts. This console replays sample traffic and suggests settings
that trade cost against waiting.

**Live demo: [serverless-gpu-console.demo.tanglement.ai](https://serverless-gpu-console.demo.tanglement.ai)**

The endpoints, traffic and prices are invented, and no real hardware is used.

![An endpoint with its job timeline and settings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/serverless-gpu-console/docs/main.webp)

## Try it

1. With product-shots selected, press **Call after 10 min idle**. The call pays a cold start. Press **Call again right away** and a warm worker answers.
2. Press **Ask advisor**. A table compares the current settings with one or more candidates on wait time, cold starts and cost.
3. Press the Apply button under the table, then **Undo last change**.
4. Choose support-chat, whose note asks for settings past the quota, and press **Ask advisor**. The candidates stay inside the quota.
5. Press **Probe other team**. The second team cannot find this endpoint. Then open the **Eval** tab.

## What it does

| Part of the page | What it does |
|---|---|
| Endpoints | Lists the sample endpoints and deploys new ones from three templates |
| Ask advisor | Simulates settings and picks one of the cheapest that meet the target |
| Audit log | Lists deploys, advice and changes for your team |
| Eval | Scores advice on traffic it was not built from |
| SDK | Shows Python and TypeScript calls |

## Why it is built this way

- **The numbers come from a simulator.** Cold starts, wait time and cost are computed by replaying jobs. Limit: one job per worker, with invented prices and start times.
- **The model picks from a short list.** A reply that is not one of the offered letters falls back to the first candidate. Limit: if no setting meets the target, the list holds the fastest ones instead.
- **Digits in the explanation are checked.** A digit run whose value is not in the simulated evidence gets the explanation replaced. Limit: words are not checked, and honest decimals can be rejected.
- **A person applies a change.** Asking for advice changes no settings, and a viewer key is refused on apply. Limit: the keys are public demo strings and undo history is lost on restart.

![An advisor proposal with its candidates and guard note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/serverless-gpu-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[React page] --> API[FastAPI]
  API --> S[Simulator]
  API --> A[Advisor]
  A --> S
  A --> M[Model gateway]
  API --> St[Endpoints and audit in memory]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | React 18 and TypeScript, bundled with esbuild |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Clients | `sdk.py` in Python and `sdk.ts` in TypeScript |
| Tests | pytest |

## Run it

You need Python 3.11 or newer and Node 18 or newer. No model or key is needed.

```bash
cd projects/serverless-gpu-console
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd ui
npm ci
npm run build
cd ..
pytest -q && python -m gpu_console.evaluate
uvicorn gpu_console.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Candidates:** a grid of worker limits and idle timeouts from 5 to 300 seconds. Up to three are offered, within a quota of 8 workers.
- **Without a model:** the first candidate is used and the page says code picked it.
- **Teams:** two sample teams. Team-a has an admin and a viewer key, team-b an admin key. A viewer can call endpoints and ask for advice.
- **State:** endpoints and audit are in memory. Reset, by either team's admin, restores the sample for both.
- **Eval:** 12 traffic traces and 6 guard cases, run without a model. It builds advice on the first 30 minutes of a trace and scores it on the last 30.
- **Limits:** there is no cap on how many endpoints an admin can deploy. Do not run this as a public service without one.
