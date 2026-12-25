# Shift feature delivery desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shift-feature-delivery-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Product teams on an hourly-shift marketplace hear many requests from workers, businesses,
support and leadership. This app takes one request from a small first version, through build
and release checks, to a call on whether it worked.

**Live demo: [shift-feature-delivery-desk-demo.tanglement.ai](https://shift-feature-delivery-desk-demo.tanglement.ai)**

The requests, projects and figures are invented.

![A request scoped into a first version, with deferred pieces and the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shift-feature-delivery-desk/docs/main.webp)

## Try it

1. The page opens on the request that starts "Workers want to see what a shift paid". Press **Scope version 1** with the **Budget** at 8 days. Version 1 uses 7 days: the earnings summary, the cash-out button and the payout endpoint it needs. Three other pieces are listed under **Deferred**, each with a reason.
2. Set **Budget** to 3 and scope again. The same three pieces stay, and a red note says they take 7 days.
3. Press **Move to next stage**. The move to build is blocked: no owner, design not reviewed, no rollback plan. Type a name in **Owner**, tick **design reviewed with product and design** and **rollback plan written**, and press it again.
4. Press it once more to see what deliver needs. Tick the three "built" boxes, **tests passing** and **behind a feature flag**, then press it to reach deliver.
5. Enter 32 in **Metric** and 2 in **Guardrail**, then press **Make the call**. It says to widen the rollout. With a guardrail of 9 it says to roll back.

## What it does

| Part | What it does |
|---|---|
| Request | Shows the request, its source, its success metric and its guardrail |
| Scope | Picks version 1 against a day budget and says why each piece is in or out |
| Stage gates | Moves a project from design to build, deliver and iterate, or lists what stops it |
| After launch | Turns a metric and a guardrail figure into a call |
| Everything in flight | A table of three sample projects, with blockers for the next stage and the latest call |

## Why it is built this way

- **Required pieces come first, with what they depend on.** Optional pieces then fill the spare days, highest value per day first. The limit: each optional piece is looked at once, so one that depends on a lower-ranked optional piece is deferred. The four sample requests have no such pair.
- **A budget that is too small is flagged, not trimmed.** Required pieces stay in version 1 and the page shows how many days they take.
- **The gates are plain code.** Build needs an owner, a reviewed design and a rollback plan. Deliver needs the required pieces built, passing tests and a flag. Iterate needs a recorded rollout above 0%, though a 0 typed after an earlier call keeps the earlier figure. They read what you type and tick, not a real repository, and optional pieces that a larger budget adds are not checked.
- **The guardrail is read before the metric.** Over its limit, the call is roll back. Otherwise the share of the gap to target, rounded to two places, decides: all of it ships, half or more widens the rollout (or, at 100%, iterates), less means rework the design. The button also works before the gates are cleared.
- **The server keeps no project state.** The page sends the project with each move and call, so a reload starts over. It also means the server takes the current stage from whoever sends it.

![The call after launch, with the share of the gap closed and the next piece to build](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shift-feature-delivery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] -->|JSON| A[FastAPI app]
  A --> S[scope.py]
  A --> L[lifecycle.py: gates, call, board]
  A --> D
  L --> S
  S --> D[data.py: requests and board]
  L --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own inline script |
| Data | Python lists in `data.py`, with no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/shift-feature-delivery-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn shiftdesk.api:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in and the app stores nothing you type.
- **API:** `/api/requests` and `/api/board` read the sample data. `/api/scope`, `/api/advance` and `/api/decide` take JSON. `/health` answers with ok.
- **Limits:** the server accepts a budget of 1 to 60 whole days, an owner name of up to 60 characters and a whole rollout figure from 0 to 100. Outside those, the page shows no useful message. An empty guardrail or metric box counts as 0.
- **Data:** four requests and a board of three projects, written by hand in `data.py`.
- **Tests:** they cover dependencies, the budget flag, the build and deliver gates, the roll back, widen, rework and ship calls, the board and an API round trip.
- **Not included:** no model, no database, no accounts and no link to a real tracker, repository or flag service.
