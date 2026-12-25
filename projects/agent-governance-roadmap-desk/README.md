# Agent Governance Roadmap Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-governance-roadmap-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Companies want to know which AI agents they run, set rules for them, and prove the rules hold.
A product manager has to choose which of those requests to build first. This desk ranks the
requests, plans six months of work, and shows which integration can block an agent and which can
only report on it.

**Live demo: [agent-governance-roadmap-desk-demo.tanglement.ai](https://agent-governance-roadmap-desk-demo.tanglement.ai)**

All customer requests, quotes, figures and agents are invented.

![The roadmap tab with ranked customer asks and the plan from January to June](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-governance-roadmap-desk/docs/main.webp)

## Try it

1. On **Roadmap**, set **Weeks per month** to 3. The line under the plan now starts with "Deferred" and lists four asks that no longer fit. Set it back to 6 and everything fits.
2. In the row about the MCP server approval list, press **+1 partner asked** twice. The ask climbs from sixth place to third, and moves from April to March. On the live page the counts are shared, so another visitor may have moved it already.
3. Open **Integrations**. The list is sorted by value per engineer-week, and the last column says which ones block and which only report.
4. Open **Policy to control**. Under **Integration** choose **Chat notifications** and press **Translate**. The page answers "Not supported" and names two integrations that can do it.
5. Press **Run 4 sample calls**. One is allowed. Three are denied, each for a different reason, and all four land in the **Audit record**.

## Screens

| Screen | What it does |
|---|---|
| Roadmap | Eight asks in order, with sliders for what matters most, and the plan from January to June |
| Success measures | Six product measures with today's value, the target and the asks tied to each |
| Integrations | Six integrations, the asks each one serves, and whether it can block an action |
| Policy to control | Turns a policy into a control, then tests agent calls against it |

## Why it is built this way

- **The order comes from a formula with four sliders.** Demand, revenue, impact and ease each give a part between 0 and 1. The sliders weigh the parts, and a confidence figure scales the result. Limit: impact, effort and confidence are ratings typed into the data, and more partners stop adding to the score once an ask has seven.
- **The plan does not overbook a month.** Asks are placed in rank order, each in the first month with enough free weeks. The rest are listed as deferred. Limit: an ask has to fit inside one month. At four weeks a month, a five-week ask is deferred even though June is empty.
- **An integration that lacks the control is turned down.** The desk compares what the policy needs with what the integration offers, and names the ones that would work. Limit: an integration that can only report is still accepted when the policy needs no more than that. The page then says "reporting only" and states the gap.
- **An agent call has to pass four tests.** The agent is known, has an owner, may use the tool, and stays in its scope. If one fails, the call is denied. Limit: the scope is compared as plain text. A path that starts inside the scope and climbs out with two dots is still allowed.

![A policy turned into a control, and four agent calls in the audit record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-governance-roadmap-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|JSON| A[FastAPI app]
  A --> C[core.py: rank, plan, translate, check a call]
  C --> D[data.py: asks, measures, integrations, policies, agents]
  A --> M[Memory: partner counts and audit record]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Data | Python lists and dictionaries in `data.py`, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/agent-governance-roadmap-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn agrd.api:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in. Partner counts and the audit record are held in memory and shared by everyone who has the page open. A restart clears them, and so does `POST /api/signal/reset`, which has no button.
- **Audit record:** the server keeps the newest 500 calls and the page shows the last 50.
- **Integration ranking:** the scores of the asks an integration serves, scaled by market size, divided by the engineer-weeks those asks need.
- **Input checks:** the server takes weights from 0 to 10, the sliders on the page go from 0 to 1, and the page asks for at least one above zero. Unknown asks, policies and integrations get a 404.
- **Tests:** the default order, the effect of weights and partner counts, monthly capacity, both translator outcomes, six agent calls, and the API.
- **Not included:** finding real agents, connecting to an identity provider, sending a control to a real agent, and saved history. No language model is called.
