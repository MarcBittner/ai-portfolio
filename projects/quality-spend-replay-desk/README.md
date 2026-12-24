# Quality Spend Replay Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quality-spend-replay-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

AI writes code faster than teams can review, test and release it. This desk helps the head of quality
and developer experience decide where next quarter's engineer-weeks go. It replays past changes as if
each investment had already been in place, and picks a plan per product area.

**Live demo: [quality-spend-replay-desk-demo.tanglement.dev](https://quality-spend-replay-desk-demo.tanglement.dev)**

The four product areas, the 180 changes and their defects are invented.

![The advised plan with its open limits, and what changes in each product area](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quality-spend-replay-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The advised plan saves 3,280 waiting hours, but two areas stay above their limit for major defects.
2. Press **Give the open defects a cause**. Set INV-117 to "Wrong amount, tax or currency", INV-145 to "Wrong permission" and SUP-143 to "Two services disagree".
3. Press **Back to the plan**. The same 30 weeks now meet all limits, because the desk knows which tests would have caught those defects.
4. Press **Faster pipeline everywhere**. It costs 24 weeks and saves 483 hours, since three areas wait longer for a reviewer or for the release day than for the pipeline.
5. Press **AI review everywhere**. Major defects at customers rise from 11 to 14. Open **Memo** for the plan in words.

## Screens

| Screen | What it does |
|---|---|
| Plan | The advised plan, your own ticks against it, limits per area, and the gain of each investment |
| Defect notes | Which kind of test could have caught each defect, and who or what decided that |
| Memo | The shown plan as text for the CTO and the area leads |
| Records | The changes as a CSV table to edit, open or download |

## How the AI is kept honest

- **The plan is calculated, not written by a model.** The language model only suggests why a defect happened. You can change each suggestion by hand.
- **A suggestion needs a quote.** The cause has to be on the list, and the quoted words have to stand in the note. Otherwise the suggestion is refused and the page says so. A real quote can still support a wrong cause.
- **It works without a model.** Rules read the notes when `LLM_GATEWAY_URL` is not set or the model fails. They place a note only when one cause fits, and leave the rest to you. The screen says which one read it.
- **AI review has to earn its place per area.** The desk counts what people found in low-risk changes, and how much of it would reach customers without them. "Yes" means a trial, since eight weeks of changes are little evidence.

![The seven investments per area, with the gain of each one in this plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quality-spend-replay-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Changes as CSV] --> P[Parser] --> C[Causes: you, file, rules]
  N[Language model with quote check] --> C
  C --> R[Replay per area and investment]
  R --> B[Best plan for the budget]
  R --> O[Your own plan]
  B --> W[React page and memo]
  O --> W
```

## Stack

| Layer | Choice |
|---|---|
| Replay and plan | Python 3.11, standard library only |
| API | FastAPI, Pydantic and Uvicorn, with httpx for the model call |
| Page | TypeScript and React 18, built with Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22, or Docker.

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn replaydesk.main:app --port 8080
```

## Technical details

- **Waiting time:** review and pipeline run side by side, so the longer one counts. The manual test round and the wait for a release day come after it.
- **Best plan:** defect limits come first, then waiting hours, then cost. The desk compares the 128 sets of investments in each area and combines the areas exactly. A test checks the result against trying each combination.
- **Removed checks:** replacing a human review or a manual round also lets through what people found there, unless a new test catches it.
- **Assumptions:** a fitting test catches 70 of 100 defects. The weeks per investment are estimates. Both are fields on the page. Next quarter's changes are assumed to look like the past ones.
- **Limits:** 3,000 changes, 8 areas and 1 MB per file. English notes only.
- **Privacy:** the server stores nothing. Your records and choices stay in the browser tab's session storage and travel with each request. Reading notes sends them to the model gateway, if one is set.
- **Not included:** connections to a code host or an issue tracker, upkeep cost of tests, and dependencies between product areas.
