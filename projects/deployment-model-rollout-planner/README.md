# Release rollout planner for three kinds of installs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deployment-model-rollout-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software team ships one release to a shared cluster, to dedicated clusters for single
customers, and to clusters that customers run themselves. A change that is safe in one can be
unsafe in another. This app answers go, window or hold for each of the three.

**Live demo: [deployment-model-rollout-planner.demo.tanglement.ai](https://deployment-model-rollout-planner.demo.tanglement.ai)**

All data is invented.

![Rollout plan with its checks for one release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-model-rollout-planner/docs/main.webp)

## Try it

1. The first case, **An ordinary service release**, is already open. Press **Run it**. You see a proposal, a tick for each check, and a rollout order: multi-tenant, then single-tenant, then customer-hosted.
2. Press **A migration that locks a table**, then **Run it**. The shared cluster is on hold, and the other two need a window booked per customer.
3. Press **A new cloud permission and outbound host**, then **Run it**. Customer-hosted installs are on hold until the customer acts.
4. Press **Schedule rollout (simulated)**. The approval is simulated, so nothing outside the app changes.
5. Under Bad proposals, press **Go on the shared database with a table lock**. The answer is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Five made-up releases, each with its facts |
| Release facts | The facts of the chosen case, such as the migration and the Kubernetes version |
| Result | The proposal, the checks, the rollout steps, then approve or reject |
| Bad proposals | Five wrong answers written by hand, to try against the checks |
| Audit | The latest 50 approvals and rejections, cleared by a restart |
| Eval | The offline evaluation and its result |

## How the AI is kept honest

- **Code re-derives each status.** A proposed plan is rejected when a status or the rollout order differs from what the release facts give. The limit: its summary sentence is not checked for being right.
- **The rollout steps are built by code.** They come from the computed statuses and reasons, not from the text a model wrote. The limit: they are fixed sentences, not commands for a real cluster.
- **Some model failures fall back.** When the gateway cannot be reached, or the reply is text with no JSON object, the page says so and shows the computed plan. The limit: some other broken replies end in an error instead.

![A wrong plan rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-model-rollout-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> D[Rules and checks in Python]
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
cd projects/deployment-model-rollout-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to turn on **Ask the model first**.

## Technical details

- **Rules:** an irreversible change holds all three. A table lock holds the shared cluster and needs a window for the other two. An old cluster version, a new permission or a new outbound host holds customer-hosted installs. Versions are compared number by number, so 1.30 is newer than 1.9.
- **Privacy:** there is no login. When a gateway is set, **Ask the model first** sends it the case text, with the visitor address the request reports. All visitors share one audit list.
- **Known fault:** after 200 runs since a restart, new runs share one number and overwrite each other, so an approval can land on another visitor's case.
- **Data:** the facts are written into the code. The app reads no real cluster or release.
- **Tests:** unit tests, and an evaluation that runs each case and each bad proposal. It exits with an error if one gives the wrong result.
- **Not included:** real scheduling, a database, user accounts.
