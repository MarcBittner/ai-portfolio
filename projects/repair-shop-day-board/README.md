# Repair shop day board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repair-shop-day-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An auto repair shop loses the day when a car waits on an approval, or a bill includes work the customer
did not agree to. This app shows each car by stage, prices the repair order and flags what needs
attention. A second panel helps a manager decide whether a change is safe to ship.

**Live demo: [repair-shop-day-board.demo.tanglement.ai](https://repair-shop-day-board.demo.tanglement.ai)**

All vehicles, prices and releases are invented.

![Day board with five repair orders by stage and one blocked for unapproved work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-shop-day-board/docs/main.webp)

## Try it

1. Open the live demo. Repair order **RO-1043** is already open and marked **BLOCK**: a belt was replaced without approval, so the total covers the approved lines only.
2. Press **Draft the customer text**. You see the built-in text and, when the model answers, a model draft below it, each with the result of its price check.
3. Press the **RO-1044** card to see a car that is ready but unpaid, then **RO-1042** to see an estimate with no answer for over four hours.
4. Under **Release gate for the team that builds this board**, press **Ready release**, **Payment test red**, **Saturday rollout** and **Rollback unknown: abstain**. The verdict reads PASS, BLOCK, REVIEW and NEEDS-INFO. Edit a fact in **Release facts** and press **Run the gate**.
5. Press **Run the labelled eval** to compare the pricing, the text check and the release rules with their labelled cases.

## What it does

The app is one page with four parts.

| Part | What it does |
|---|---|
| Day board | Cards by stage, from estimate to paid, with flags |
| Repair order | Priced lines, approval and work done, and the customer text |
| Release gate | Release facts checked against eight rules, with the evidence for each |
| Eval | Results on the labelled cases, with recall and precision for each release verdict |

## How the AI is kept honest

- **Code sets the prices and the verdicts.** The model writes the customer text or, if ticked, explains a failing rule. It does not change a total, a flag or a verdict.
- **Each draft is checked for dollar figures.** The check reads a number after a `$` sign, to two decimals. A draft is marked as rejected if such an amount is not a line, subtotal or total of that order, or if the order total is missing. Prices written another way, extra decimals, a known figure in the wrong sentence and some long figures without a comma get through.
- **An explanation has to cite a failing rule.** The check reads ids written one to a bracket, such as `[R1]`. With no such id, or with one that did not fail, the answer is marked as rejected. The reasoning beside the ids is not checked.
- **A missing fact stops the gate.** With values of the expected types, a fact that is left out or set to `null` gives NEEDS-INFO. A value of the wrong type can make the request fail, and a wrong fact typed as true still passes.
- **The page works without a model.** The code builds the customer text and the explanation itself.

![A blocked repair order with the built-in text and a checked model draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-shop-day-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[shop.py: prices, flags, text check]
  A --> G[core.py: release rules from spec.json]
  A -->|optional| M[model gateway]
  M --> S
  M --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Rules | Data in `spec.json`, applied by `core.py` |
| Model | Optional, through a model gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. The app then runs at http://localhost:8040.

```bash
./run.sh setup
./run.sh test
PYTHON=.venv/bin/python ./run.sh serve
```

Without `LLM_GATEWAY_URL` set, the model checkbox is turned off.

## Technical details

- **Money:** amounts are integer cents. Labor is $165.00 an hour, shop supplies are 5% of labor up to $35.00, and tax is 8.25% on parts and supplies, rounded down.
- **Board flags:** F1 work without approval, F2 estimate unanswered for over four hours, F3 ready but unpaid, F4 some lines approved and others not, on a ready or paid car.
- **Release rules:** with values of the expected types, a missing fact gives NEEDS-INFO first, then a failed blocking rule gives BLOCK, then any other failure gives REVIEW.
- **API:** `GET /health`, `/api/config`, `/api/board`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/text` and `POST /api/check`.
- **Privacy:** there is no database and no sign-in. A model request carries the order details or the failing release rules with their values, plus an address from the forwarding header or the connection, for rate limiting.
- **Data:** orders are written into `shop.py` and release cases into `spec.json`. The labelled cases are few and were written with the rules, so a full score shows consistency, not accuracy on real shops.
- **Not included:** payments, sending messages, accounts and editing repair orders.
