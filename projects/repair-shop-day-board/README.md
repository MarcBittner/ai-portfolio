# Repair shop day board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repair-shop-day-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An auto repair shop loses the day when a car waits on an approval, or a bill includes work the customer
did not agree to. This app shows each car by stage, prices the repair order and flags what needs
attention. A second panel helps the engineering manager decide whether a change is safe to ship to shops.

**Live demo: [repair-shop-day-board-demo.tanglement.dev](https://repair-shop-day-board-demo.tanglement.dev)**

All vehicles, prices and releases are invented.

![Day board with five repair orders by stage and one blocked for unapproved work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-shop-day-board/docs/board.webp)

## Try it

1. Open the live demo. Repair order **RO-1043** is already open and marked **BLOCK**: a belt was replaced without approval, so the total covers the approved lines only.
2. Press **Draft the customer text**. You see the built-in text, then a model draft when the model answers, each with the result of its price check. The model is small, so its wording can be rough.
3. Press the **RO-1044** card to see a car that is ready but unpaid, then **RO-1042** to see an estimate with no answer for six hours.
4. Under **Release gate for the team that builds this board**, press **Ready release**, **Payment test red**, **Saturday rollout** and **Rollback unknown: abstain**. The verdict reads PASS, BLOCK, REVIEW and NEEDS-INFO. Edit a fact in **Release facts** and press **Run the gate**.
5. Press **Run the labelled eval** to compare the pricing, the text check and the release rules with their labelled cases.

## Screens

The app is one page with four parts.

| Part | What it does |
|---|---|
| Day board | Cards in six columns, from estimate to paid, with flags |
| Repair order | Priced lines, approval and work done, the next step and the customer text |
| Release gate | Release facts checked against eight rules, with the evidence for each |
| Eval | Results on the labelled cases, with recall and precision for each release verdict |

## How the AI is kept honest

- **Code sets the prices and the verdicts.** The model writes the customer text, or explains a failing release rule when you tick that box. It does not change a total, a flag or a verdict.
- **A draft with an unknown dollar figure is marked as rejected.** The check reads amounts written with a `$` sign and compares them with the lines and totals of that order. It also requires the order total. It does not catch a known figure used in the wrong sentence, or a price written without the sign.
- **An explanation has to cite a failing rule.** An answer with no rule id, or with an id that did not fail, is marked as rejected. The check reads the ids, not the reasoning beside them.
- **Missing facts stop the gate.** If a fact a rule needs is absent or empty, the verdict is NEEDS-INFO rather than a guess. A wrong fact typed as true still passes.
- **The page works without a model.** The built-in text and the built-in explanation come from the code, and the page shows them when the model is busy.

![A blocked repair order with the built-in text and a checked model draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-shop-day-board/docs/checked-text.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[shop.py: prices, flags, text check]
  A --> G[core.py: release rules from spec.json]
  A -->|optional| M[OpenAI-compatible model gateway]
  M --> S
  M --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with plain JavaScript |
| Rules | Data in `spec.json`, applied by `core.py` |
| Model | Optional, through an OpenAI-compatible gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. The app then runs at `http://localhost:8040`.

```bash
./run.sh setup
./run.sh test
PYTHON=.venv/bin/python ./run.sh serve
```

To get model drafts, set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint before `serve`. Without it, the model checkbox is turned off.

## Technical details

- **Money:** amounts are integer cents. Labor is $165.00 an hour, shop supplies are 5% of labor up to $35.00, and tax is 8.25% on parts and supplies, rounded down.
- **Board flags:** F1 work without approval, F2 estimate unanswered for over four hours, F3 ready but unpaid, F4 declined recommended work.
- **Release rules:** a missing fact gives NEEDS-INFO first, then a failed blocking rule gives BLOCK, then any other failure gives REVIEW.
- **Endpoints:** `GET /health`, `/api/config`, `/api/board`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/text` and `POST /api/check`.
- **Privacy:** there is no database and no sign-in. A model request carries the invented order or release facts and the visitor address, which the gateway uses for its rate limit.
- **Data:** orders are written into `shop.py` and release cases into `spec.json`. The labelled cases are few and were written with the rules, so a full score shows consistency, not accuracy on real shops.
- **Not included:** payments, sending messages, accounts and editing repair orders.
