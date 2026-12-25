# Plan a short-lived copy of a product for one branch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://branch-environment-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Engineers and AI agents need a safe place to test one change without sharing a database.
This app works out what such a test copy would contain, how long it takes, what it costs
and what is not allowed, then plays out its life on a simulated account.

**Live demo: [branch-environment-planner.demo.tanglement.ai](https://branch-environment-planner.demo.tanglement.ai)**

The product, a card marketplace, and all figures are invented. No cloud account is touched.

![The plan for a pricing change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/branch-environment-planner/docs/main.webp)

## Try it

1. Open the page. The plan for **Engineer changes card pricing** appears, which can take a moment. Press **Spin it up (simulated)**.
2. Press **AI agent changes loan terms, asks for 12 hours**. It is blocked. Press **Use the safe version**, then spin it up.
3. Press **Move the clock 4 hours**. The log shows the agent's environment torn down.
4. Press **Search bug, asks for real customer data**. Raw data is blocked, and the safe version uses a masked copy. Then press **Snapshot and remove** to clear the unowned resources.
5. Press **Read my request**. The sentence above it fills in the form, and a new plan appears.

## What it does

| Part | What it does |
|---|---|
| Plan the environment | Picks the services to copy, orders the build steps, prices them and checks the guardrails |
| Running environments | Holds what you spun up, with the hours left and a delete button |
| Leftovers nobody owns | Lists hand-made resources with their monthly cost and removes them |
| Log | Shows the latest things the simulated account created and deleted |

## How the AI is kept honest

- **Code builds the plan and applies the guardrails.** The model is used to read a typed sentence into form fields and to word a finished plan. The server rejects a blocked request. The limit: three guardrails can block a request: raw data, lifetime and budget.
- **The word rules hold on to what they spot.** An agent, a raw-data ask or a service area that they find is not removed by the model's answer. The limit: they miss wording such as the plural "agents", and the model sets the hours, so it can set fewer than you asked and pass the lifetime cap.
- **A model note with a new run of the digits 0 to 9 is replaced.** A note over 600 characters is replaced too, and the template is shown. The limit: known digits can be joined into a wrong number, and a number written as a word or a wrong sentence without digits passes.
- **The delete time is set when an environment is created.** Moving the simulated clock past it tears the environment down. The limit: it is all held in memory, and nothing runs in a cloud.

![A blocked request from an AI agent with its safe version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/branch-environment-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner and guardrails]
  A --> F[Simulated account and clock]
  F --> P
  A --> L[Request reading and notes]
  L -.->|if configured| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| State | in memory, per open page |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` word rules and a template do the two jobs.

```bash
cd projects/branch-environment-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn branchenv.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Copying:** a branch copies the services whose files changed and the services that call them. A change under `libs/` copies all six. With no service changed, web and api are copied.
- **Database:** the plan gives each environment its own. For a masked copy, masking comes before the services start.
- **Caps:** an engineer may ask for 72 hours and an agent for 4. One environment may cost up to 25 dollars. One open page can run 8 at once.
- **Agent role:** the limited role for agents is described in the plan, not created.
- **Model call:** no API key and no model name are sent. The gateway gets the typed sentence or the plan's summary, and the caller's forwarded or direct address in an `x-visitor-id` header.
- **Figures:** prices and durations are made-up constants, not a quote from any cloud.
- **Tests:** they cover copying, guardrails, teardown, the leftover sweep and the model checks.
