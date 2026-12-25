# Platform scale planning desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-scale-planning-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Whoever owns reliability at a growing software company has to know which limits will be hit
next, whom to hire and what vendors will cost. This app works those out for one platform and
drafts short notes about them.

**Live demo: [platform-scale-planning-desk.demo.tanglement.ai](https://platform-scale-planning-desk.demo.tanglement.ai)**

The company, its numbers and its incidents are invented.

![Hard limits and the months left before each is reached](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-scale-planning-desk/docs/main.webp)

## Try it

1. On **1. Growth and limits**, press **Surge 14%**. The database write limit turns late, because its fix takes longer than the time left after a safety buffer.
2. Press **Fast 8%**, then **2. Six-month plan**. Demand is over capacity and the plan calls for a database administrator, a platform engineer and an engineering manager. Press **Draft the six-month summary**.
3. Press **3. Vendors and margin**, leave Datadog selected and press **Draft the negotiation brief**.
4. Press **4. Uptime and Support**, pick INC-406 and press **Draft the Support note**.
5. Read the line under each draft: it says whether the model's text passed or the template is shown. Then open **Eval** and press **Run eval**.

## Screens

| Screen | What it does |
|---|---|
| Growth and limits | Six hard limits, months until each is reached and whether the fix can ship in time |
| Six-month plan | Engineer-weeks of work against capacity, and hiring triggers |
| Vendors and margin | Projected spend for four vendors, ways to cut it and the effect on gross margin |
| Uptime and Support | Uptime per service from incident windows, and a note for Support |
| Eval | Offline checks of the arithmetic and of the citation checker |

## How the AI is kept honest

- **Code does the arithmetic first.** Limits, demand, hires, spend and uptime are computed, then handed to the model as numbered facts. The limit: the elasticities and efforts behind them are assumptions.
- **Drafts are checked for citations.** Code looks for a fact number in each sentence and shows the template when one is missing. The limit: it splits only at end punctuation followed by white space, and reads only the [F1] form.
- **Digits are compared with the cited facts.** Numbers spelled in words are not checked.
- **No gateway is needed to try it.** With none set, the page shows the template and says so.

![A drafted note with the result of its check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-scale-planning-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> C[Limits, plan, vendors, uptime]
  C --> F[Numbered facts and template]
  F -.optional.-> G[Model gateway]
  G --> K[Citation checker]
  K --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Data | Invented platform, no database |
| Model | Optional, reached through a gateway |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m scaledesk.evaluate
uvicorn scaledesk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Limits.** Load grows with traffic growth raised to a per-resource elasticity. A limit is late when months to the limit, minus months to ship the fix, minus 1.5 months, rounds to below zero.
- **Hiring.** Demand over capacity calls for platform engineers. Database work of 30% or more calls for an administrator. More direct reports than 8, with no manager, calls for a manager.
- **Uptime.** Overlapping minutes count once, at the worse impact.
- **Eval.** It runs 14 rules and 9 checker cases without a model.
- **Privacy.** With a gateway set, the facts and the visitor's address go to it. The page takes no typed text for drafts.
- **Not included.** No real monitoring or billing data, no sign-in and no editing of the figures.
