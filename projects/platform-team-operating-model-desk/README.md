# Platform team operating model desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-team-operating-model-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

The lead of a developer platform team has to keep shared tools reliable while still moving the
roadmap. This app shows how much of each tool's error budget is left, what that does to each
squad's time, and what the last incidents looked like.

**Live demo: [platform-team-operating-model-desk-demo.tanglement.ai](https://platform-team-operating-model-desk-demo.tanglement.ai)**

The teams, tools, incidents and figures are invented.

![Teams on the paved road and the error budgets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-team-operating-model-desk/docs/main.webp)

## Try it

1. Read the estate table to see how each business unit stands on the paved road.
2. In the table of objectives, the artifact registry is past its budget and its **Alert** column reads page.
3. In the operating model, the registry squad has 10% of its time for roadmap work, while squads with a healthy budget keep 70%.
4. Under incident handling, press the "SEV2" button about slow artifact pulls, then **Draft blameless postmortem**.
5. Read the roadmap: wave 2, consolidating registries, names the registry budget as its gate.

## What it does

| Part | What it does |
|---|---|
| Estate | Paved road, central registry, scan gates and legacy pipelines by business unit |
| Error budgets | An objective, budget left, burn rates and alert for four tools |
| Incidents | Two written incidents with timelines and a postmortem built from them |
| Operating model | Roadmap and reliability time per squad, on-call rota and standards adoption |
| Roadmap | Four migration waves with the gate and work for each |

## Why it is built this way

- **Squad time follows the budget.** A squad whose budget is overspent gets 10% for roadmap work, one with less than a quarter left 40%, otherwise 70%. The limit: the three levels are a fixed rule.
- **Alerts use two windows.** A page needs a one hour burn of at least 14.4 times and a six hour burn of at least 6 times. The limit: the burn rates are fixed numbers in the data.
- **The postmortem is assembled, not written by a model.** It is built from the incident record and the tool's data. The limit: it adds no analysis of its own.

![Squad time and the migration waves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-team-operating-model-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  D[Seeded teams, tools and incidents] --> R[Budgets, capacity and roadmap]
  A --> R
  A --> M[Postmortem text]
  D --> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Data | No database |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn platformdesk.api:app --port 8080
```

## Technical details

- **Data.** 48 teams, 4 tools and 14 engineers in 4 squads. The teams are built from a fixed seed, so each start shows the same figures.
- **Alerts.** A ticket is raised when both burn rates are at least 1 and a page is not due.
- **Gates.** The gate on each roadmap wave is written text. The code does not check it or block a wave.
- **Privacy and state.** The page only reads data.
- **Not included.** No connection to real tools or monitoring, no sign-in and no editing.
