# Platform roadmap and environment planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-roadmap-environment-planner-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A platform engineering manager has one quarter, a fixed team and a product that runs as shared
SaaS, as single-customer installs and in a government cloud. This app plans the quarter from
the team's capacity and shows what happens to each planned item in each of the three places.

**Live demo: [platform-roadmap-environment-planner-demo.tanglement.ai](https://platform-roadmap-environment-planner-demo.tanglement.ai)**

The team, investments and costs are invented.

![A planned quarter with its ranked investments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-roadmap-environment-planner/docs/main.webp)

## Try it

1. Press **A steady quarter, seven engineers**. The service template, the data-model linter and the model gateway are in, with the tenant configuration service pulled in for the gateway.
2. Press **A government-cloud commitment lands**. The model gateway comes off the roadmap and the deploy pipeline moves in, shipping to government cloud as a variant.
3. Press **Two engineers still ramping**. Capacity drops from 5.95 to 5.1 engineer-quarters and the team notes say who should not get the deploy pipeline.
4. Press **A rough on-call quarter**. On-call time doubles and capacity drops to 4.9.
5. Under "Plans a hurried manager might approve", press **Check this plan** on each. Each is rejected with a reason.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Pick the quarter | Four situations to choose between |
| Ranked investments | A build, buy or leave-to-product call, a cost and an outcome for each |
| Delivery order | Planned items in dependency order with a status per environment |
| Team | Notes on how full the plan is |
| Plans a hurried manager might approve | Five wrong plans and the checker's answer |

## Why it is built this way

- **Capacity is explicit.** New engineers count for half and on-call takes 15% per unit of load off the top. The limit: these are fixed assumptions, not measured.
- **The call is a short rule.** One user team and no differentiator means leave it there. A non-differentiator whose purchase costs under 60% of building means buy. The rest is build.
- **Environment status is per item.** A held or changed item names its reason. The limit: the reasons are written into the code.
- **A separate function checks picks.** It rejects an unknown or product-team item, a blocked item in a quarter that commits to government cloud, a missing earlier dependency and an overspend. It does not judge whether the picks are the right ones.

![Status per environment and the rejected plans](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-roadmap-environment-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  D[Investments and quarters in code] --> E[Planner]
  D --> C[Plan checker]
  A --> E
  A --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Data | No database |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn roadmap.api:app --port 8080
```

## Technical details

- **Ranking.** A score from customer pull, manual work saved and reliability, divided by build effort. The planner goes down that list, sets aside items left to a product team or blocked, and takes each other item, with its dependencies, if it fits.
- **Costs.** A bought item costs its purchase effort plus 0.2 for integration. A government-cloud quarter adds the variant cost to items that need one.
- **No model.** The plan comes from the rules above.
- **Privacy and state.** The app code stores no visitor data.
- **Not included.** You cannot edit the team or the investments on the page, and there is no sign-in.
