# Film Render Budget Planner

[![Live demo](https://img.shields.io/badge/live_demo-offline-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/film-render-budget-planner)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A studio making a long film with AI video tools has a fixed credit budget and a deadline. It has
to decide which tool renders each shot, and failed renders cost money too. This demo splits a
story into shots and plans that choice.

**Live demo: [none running at present, use the code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/film-render-budget-planner)**

The video tools, prices, speeds and failure rates are invented. No video is rendered.

![A render plan with cost, model per shot and the render queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/film-render-budget-planner/docs/main.webp)

## Try it

1. Start the app as under Run it. Keep the first **Sample brief** and press **Split into shots (rules)**. Seven shots appear.
2. Press **Plan the render**. The plan costs 53.3 of 60 credits, 79.96 per finished minute, and meets its deadline.
3. Tick the outage box for **Wide Scenic**. Average quality falls from 0.744 to 0.607.
4. Set **Budget (credits)** to 10 and press **Plan the render**. The page says it cannot plan and gives the cheapest possible cost.
5. Open **2. Checks and eval** to see sample model replies being accepted or rejected, and the planner score.

## Screens

| Screen | What it does |
|---|---|
| Plan a film | Takes the story, length, budget and deadline; shows shots, the plan, the render queue and a budget sweep |
| Checks and eval | Runs sample replies through the shot checks and compares the planner with exhaustive search |

## How the AI is kept honest

- **The model only describes shots.** Its reply holds 4 to 8 shots, each with a description and a need. Code assigns the durations from that count and picks the tool and tier. A caller of the planning endpoint can send its own shot lengths, up to 10 seconds.
- **A model's shot list is checked before it is used.** Extra fields, unknown needs or a shot count outside 4 to 8 bring back the rules split with the reason. So do descriptions with an http link or words such as "budget". The word test is crude: "end credits" is rejected too.
- **Retries are priced in.** Expected cost and render time are divided by one minus the failure rate. These are averages, so a real run could cost more.
- **The planner is scored against exhaustive search.** On 40 random five-shot films it reaches 0.9903 of the best quality on average and 0.9485 at worst. The score covers the budget step, not deadlines or outages.
- **The plan says whether the deadline is met.** If the first plan misses it, the planner tries other options for the shot that finishes last, and keeps one that shortens the queue within budget. Times are compared to a tenth of a second. It is a shortcut, so "missed" does not prove that no plan could meet it.

![The checks screen with rejected replies and the planner score](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/film-render-budget-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules split]
  A -->|optional| G[Model gateway]
  G --> C[Shot checks]
  A --> P[Planner]
  P --> Q[Queue schedule]
  A --> E[Eval]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Model | Optional, behind the address in `LLM_GATEWAY_URL` |
| State | In memory |
| Tests | pytest |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/film-render-budget-planner
pip install -e ".[dev]"
pytest -q
uvicorn render_planner.api:app --port 8080
```

Without `LLM_GATEWAY_URL`, the button **Split with the model** is disabled.

## Technical details

- **Planning:** each shot starts on its cheapest option. Code then buys the upgrade with the most quality per credit that still fits.
- **Catalog:** five video tools and two tiers, draft and final, each tool with a maximum clip length.
- **Privacy:** the story can leave the app only through the model gateway.
- **Known limits:** more budget can give lower quality in the sweep, because meeting the deadline trades quality for speed. The first sweep row can read infeasible through rounding. A gateway answer of the wrong shape causes a server error. On a long film, a model reply with few shots can give shots over 10 seconds, which planning refuses.
- **Not included:** video rendering, sign-in and saved projects.
- **App endpoints:** `GET /`, `/health`, `/api/catalog`, `POST /api/shots`, `POST /api/plan`, `POST /api/sweep`, `/api/attacks` and `/api/eval`.
