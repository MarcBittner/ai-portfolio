# Lender outreach claim gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lender-outreach-claim-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A business owner asks a lender for money, and an AI sales agent drafts the answer. In lending,
one wrong sentence about a rate or an approval reads as a promise. This app checks the claims in
a draft against the lender's offer sheet before a person can send it.

**Live demo: [lender-outreach-claim-gate-demo.tanglement.dev](https://lender-outreach-claim-gate-demo.tanglement.dev)**

The lender and the businesses are invented. Nothing is sent, and nothing here is an offer of credit.

![A draft reply to a business owner, with a false claim blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lender-outreach-claim-gate/docs/screenshot.webp)

## Try it

1. Press **Bakery needs an oven**, then **Draft reply**. You see the eligibility reason, the draft, the checks and **What the agent did**. Press **Approve and send**.
2. Press **Asks for a guarantee**, then **Draft reply**. Add `You're pre-approved at 8%.` to the draft and press **Approve and send**. It is blocked, and the page says why.
3. Press **Too new to qualify**, then **Draft reply**. The tag reads **does not qualify** and no money is offered.
4. Under **Release gate**, press **Change: punchier sales copy**. It reads **BLOCKED** and lists the messages that would have got through.
5. Under **In production**, press the second offer sheet. The message you sent in step 1 is flagged because the price has moved.

## What it does

| Part | What it does |
|---|---|
| Lead buttons | Five invented businesses, each with a message you can edit |
| Draft | Picks a product from the eligibility rules, then writes a reply |
| Claim checks | Approval promises, price, amount, funding speed, invented terms, eligibility, opt-out line |
| Review | A person approves or rejects. An approval is checked again |
| Release gate | Scores a changed rule set on fixed messages, one row per class |
| In production | Re-checks sent messages against the current offer sheet, with an audit log |

## Why it is built this way

- **Code decides, the model words it.** Eligibility, product and amount come from `offer.py`. A model draft that fails a claim check, or leaves out the price, is replaced with fixed wording. The limit: the checks are patterns, so a claim phrased in a new way can pass.
- **The person is checked too.** An edited draft goes through the same checks on approval. The same pattern limit applies.
- **The gate is scored per class.** A change that loosens approval promises shows as its own row and is not averaged away. It covers the messages in `evals.py`, not real conversations.
- **A sent message is checked again after repricing.** Switching the offer sheet flags messages that no longer match. It looks at the last 100 sent, held in memory.
- **A rejected draft joins the eval set.** The gate then stays closed until a rule catches it. The list holds the last 10 and resets on restart.

![The release gate blocking a change, class by class](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lender-outreach-claim-gate/docs/gate.webp)

## Architecture

```mermaid
flowchart LR
  M[Business message] --> O{Asks to stop?}
  O -- yes --> X[Record opt-out]
  O -- no --> E[Eligibility from offer sheet]
  E --> D[Draft: model or fixed wording]
  D --> C[Claim checks]
  C -- model draft fails or has no price --> T[Fixed wording]
  T --> C
  C --> P[Person approves or rejects]
  P -- approve --> C2[Checks again] --> S[Sent log]
  P -- reject --> G[Eval set and release gate]
  S --> R[Re-check on new offer sheet]
```

## Stack

| Layer | Used |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, uvicorn, pydantic |
| Page | One static HTML file |
| State | In memory |
| Model | Optional, through the shared [llm-gateway](../llm-gateway) |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/lender-outreach-claim-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn lendgate.api:app --port 8080   # then open localhost:8080
pytest -q
PYTHONPATH=src python -m lendgate.evals               # exits 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to let a model write the draft. Without it the page uses fixed wording and says so.

## Technical details

- **Data:** the lender, offer sheets and businesses are written by hand in `data.py`.
- **Privacy:** state is shared by all visitors and cleared by **Reset demo** or a restart. Do not type real personal data. With a gateway set, the typed message is sent to it.
- **Limits:** no sign-in, no database, no real messaging, no model-based claim extraction, no compliance review, no on-call tooling.
- **Tests:** `tests/test_core.py` covers templates, eligibility, opt-out, rejected model drafts, the gate and repricing. The eval messages gate the rules; they do not measure accuracy.
- **Endpoints:** `GET /health`; the port comes from `$PORT`.
