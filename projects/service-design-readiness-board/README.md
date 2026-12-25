# Service design readiness board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-design-readiness-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A design for a service that moves money can look finished and still lack
backups or safe retries. This app reviews declared facts about a design, orders
the gaps into a plan and checks written decisions.

**Live demo: [service-design-readiness-demo.tanglement.dev](https://service-design-readiness-demo.tanglement.dev)**

The designs, figures and team are invented.

![A first draft held by the review, with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-design-readiness-board/docs/main.webp)

## Try it

1. Press **Wallet top-up and refunds v2: first draft**. The verdict is hold, with findings by severity and layer.
2. Press **Write review note**. A short note appears with a line saying what wrote it.
3. Open **2. Plan to production** and press **Build plan for the selected design**. Gaps are listed by finish day with what each waits for.
4. Open **3. Capacity and cost** and press **Size it**. You see nodes, shards and a monthly cost.
5. Open **4. Decision ledger**, press **Blank the owner and a reason**, then **Record decision**. It is refused, with reasons.

## What it does

| Part of the page | What it does |
|---|---|
| Design review | Runs twenty-three checks across eight layers |
| Plan to production | Orders open findings by their dependencies and shows the critical path |
| Capacity and cost | Sizes the service and database for a peak load |
| Decision ledger | Accepts or refuses a written trade-off and ranks its options |

## Why it is built this way

- **Plain rules give the verdict.** One critical finding or three high ones means hold. Limit: the checks read what the design declares, not the running system.
- **The plan follows stated dependencies.** A finding is scheduled after the open findings it waits on. Limit: day counts are fixed by severity and are not estimates of real work.
- **The model note is checked for figures.** A figure of two or more digits that is in neither the text sent to the model nor the rules-written note gets the reply replaced. Limit: single digits and wording are not checked.
- **A decision needs its trade-off filled in.** It is refused without two option entries, scores on five axes, a team owner or a review date, and an option named differently from the chosen one needs a reason. Limit: any text passes as a date, and a reason is checked only for its length.

![The plan to production with its critical path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-design-readiness-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> R[Review rules]
  R --> L[Plan and critical path]
  R --> N[Note: model or rules]
  P --> C[Capacity model]
  P --> D[Decision checks]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page with a small script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. No model or key is needed.

```bash
cd projects/service-design-readiness-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn sdrb.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Samples:** three versions of one wallet design, from first draft to ready.
- **Capacity:** node and shard counts are rounded up, with at least two nodes. Prices are planning figures you can change.
- **Privacy:** with a gateway set and the model box ticked, the design label, verdict and up to five findings are sent to it. Do not enter real designs.
- **State:** the app keeps no database. A decision is checked and its options ranked, and it is not stored.
- **Tests:** they cover the review, the plan, capacity, decisions and the note check without calling a real model.
