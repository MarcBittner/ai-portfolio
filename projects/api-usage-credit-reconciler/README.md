# API usage and credit reconciler

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://api-usage-credit-reconciler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company that charges for its API by usage gets billing disputes: a retried request charged
twice, a failed one charged anyway, a new price applied to old use. This app works out one
account's bill again and shows the credit owed.

**Live demo: [api-usage-credit-reconciler.demo.tanglement.ai](https://api-usage-credit-reconciler.demo.tanglement.ai)**

All accounts, events and prices are invented.

![A usage window, the checks run by code and the proposed credit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-usage-credit-reconciler/docs/main.webp)

## Try it

1. **Client retries billed twice** is already selected. Press **Run it**. Events u3 and u5 are flagged as duplicates, and the result is a credit of 12300 micro-credits.
2. Press **Post the credit memo (simulated)**. No money moves.
3. Choose **New rate applied to old usage** and press **Run it**. The window was billed at the later price, so 2000 micro-credits come back.
4. Choose **Everything matches** and press **Run it**. The page says "No change proposed".
5. Under **Bad proposals**, press **Reprices old usage at the new rate**. The answer is rejected: it says 27000 where the code gets 25000.

## What it does

| Part | What it does |
|---|---|
| Cases | Four prepared usage windows, with what the billing job charged for each event |
| Run it | Shows the code's own proposal with its checks and follow-up steps, or says no change is needed |
| Ask the model first | Lets a model propose, then puts its answer through the same checks |
| Bad proposals | Five hand-made wrong answers, to see each one rejected |
| Audit | Recent decisions, with the time in UTC |
| Eval | The cases and wrong answers checked by code, with a pass or fail |

## How the AI is kept honest

- **Code recomputes the model's answer.** The app reads the reply from its first opening brace to its last closing brace. An answer that differs from the code's in either list or either total is not shown as the proposal. Limit: a right answer with other braces around it is not read.
- **The page has its own answer to fall back on.** On the three cases that need a credit, if no gateway is set, the call fails, the gateway replies from its offline tier, or the text has no braces, you get the code's answer and a note saying why. Limit: a slow gateway holds the run, and some badly shaped replies, such as a null text or a list inside a list, end in a server error.
- **Each event is priced at its own time.** The rate card has dated prices, and cost is counted in whole micro-credits, with halves rounded up. Limit: the card and the events are fixed in the code, so you cannot enter your own.
- **The first event on an idempotency key is the one that counts.** Later events with that key are duplicates. Limit: if the first one failed and its retry worked, the retry is still a duplicate, so that key is billed nothing.
- **Approving moves no money.** Limit: the decision call does not check who made the run, so another caller can approve or reject it.

![A wrong proposal rejected, with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-usage-credit-reconciler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules: recompute and verify]
  A -->|optional| G[LLM gateway]
  G -->|proposal| R
  A --> M[(Runs and audit in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | one static HTML file with an inline script |
| Model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/api-usage-credit-reconciler
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate   # exits 1 if a case fails
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open port 8080 on your machine. To try **Ask the model first** with a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key.

## Technical details

- **Privacy:** the demo has no login and no database. When a gateway is set and you ask the model about a case that needs a credit, your address (from `x-forwarded-for`, or the connection) goes to it as `x-visitor-id`, with the usage window.
- **Model call:** the request carries no model name and no key. The model is not asked about the case that needs no credit.
- **Rules:** a first-seen event with status 500 or above costs nothing. The adjustment is the billed total minus the recomputed total.
- **Checks:** listed ids must be in the window, both lists and both totals must agree, and an adjustment of zero is rejected.
- **Data:** the cases are written for this demo, so the eval tests the rules, not real accuracy.
- **Not included:** reading real meter logs, posting a real memo, user accounts.
