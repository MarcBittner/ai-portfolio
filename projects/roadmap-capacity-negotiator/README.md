# Roadmap capacity negotiator

![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering leader has to say each quarter what fits, when sales, support, compliance and the
business all want more than the teams can build. This app works out what fits in the quarter and
what does not.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/roadmap-capacity-negotiator)**

The company, its five teams and its thirteen requests are invented.

![Quarter plan with team budgets and the requests that fit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roadmap-capacity-negotiator/docs/main.webp)

## Try it

1. Start the app as under Run it and open http://localhost:8000. On **Quarter plan**, Connectors holds 15 weeks for reliability.
2. Tick **Runtime loses an engineer for the quarter**. The encryption request now misses its week 9 deadline by one week and the plan is blocked. Untick it.
3. Tick **Take Connectors' bug reserve to fund more features**. One more request fits, and the plan is blocked by policy.
4. Open **Intake a request** and press **Sort it** on the first sample. The keyword rules place it with Connectors, and the Oracle capture request is bumped.
5. Open **Check the checks** to see the planner cases, the keyword rules' intake score and the draft guards.

## Screens

| Screen | What it does |
|---|---|
| Quarter plan | Team budgets, each request as committed or deferred, with reasons for the deferred, what-if boxes and draft replies |
| Intake a request | Places a typed or sample request by keyword rules (Control plane if none match) and, with a model, by the model |
| Board note | A short update for the board, drafted by a model |
| Check the checks | Planner cases, intake scores and draft guard cases |

## How the AI is kept honest

- **Code decides the plan.** Capacity, commitments, deadline misses and the hiring verdict are plain functions. A model also sorts incoming requests.
- **Drafts get a text check.** A reply must begin with the requester's function name, contain a phrase such as "next quarter" or "deferred", and pass a check of its digits against the facts. These are text matches, so a reply can meet them and still be wrong.
- **Promises are caught by a word list.** Words such as "guarantee" reject a draft. A promise worded another way can pass.
- **A board note gets a hiring check.** When a hire is recommended, the note must mention that team's name, and some "no hire" wordings reject it. These are loose word matches.
- **The keyword score is reported honestly.** The rules were written against one set of requests, so the app also shows their score on a separate set, where they do worse.

![A what-if that borrows the bug reserve, with the plan blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roadmap-capacity-negotiator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[engine.py: plan, hiring, keyword rules]
  A --> D[draft.py: facts, prompts, checks]
  E --> L[library.py: teams and requests]
  A --> G[gateway.py]
  G -->|optional| M[model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Data | Teams and requests in `library.py` |
| Model | Optional, through a gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/uvicorn rcn.api:app --port 8000
```

Set `LLM_GATEWAY_URL` for model sorting and drafts. Without it the page says the model was not used.

## Technical details

- **Team budget:** capacity minus severity 1 and 2 bug weeks (which one what-if adds back) and on-call share, then a 30% hold on the rest when the error budget is overspent.
- **Order of work:** requests with hard deadlines first, then by money at stake per week. A dependent request starts after the one it needs, and a request is committed if it finishes within 13 weeks.
- **Hiring:** at most one team per quarter. A team needs enough high-value work unfunded now and queued next quarter, with its error budget not overspent.
- **API:** `GET /health`, `/api/state`, `/api/check`, `/api/metrics` and `/api/job/{job}`, and `POST /api/plan`, `/api/intake`, `/api/reply/{request}` and `/api/board`.
- **Privacy:** there is no database and no sign-in. The page sends intake text to the model when one is set.
- **Not included:** ticket trackers, saved plans and real company data.
