# Architecture change board gate

[![Live demo: none listed](https://img.shields.io/badge/live_demo-none_listed-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/architecture-change-board-gate#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A change board has to decide whether a new system design may be built. This app works out how
often the whole chain of parts would be up, checks two safety rules, and says approve or block.

**Live demo: [no public address is listed, run it locally](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/architecture-change-board-gate#run-it)**

All designs and figures are invented.

![A design, the checks run by code and a block decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/architecture-change-board-gate/docs/main.webp)

## Try it

1. **Claims intake, option A** is already selected. Press **Run it**. The result is a block: one service has a single replica, the document store holds personal data unencrypted, and the chain misses its target.
2. Press **Record the board decision (simulated)**. A line appears under **Audit** and nothing outside changes.
3. Choose **Claims intake, option B** and press **Run it**. The page says "No change proposed".
4. Choose **Four nines on three nines parts** and press **Run it**. No rule is broken, yet the three parts together miss the 99.99% target.
5. Under **Bad proposals**, press **Takes the weakest part as the composite**. It is rejected: it says 999000 parts per million where the code gets 998300.

## What it does

| Part | What it does |
|---|---|
| Cases | Four prepared designs, each a chain of parts with a target |
| Run it | Shows the code's own proposal with its checks and follow-up notes, or says no change is needed |
| Ask the model first | Lets a model propose, then puts its answer through the same checks |
| Bad proposals | Five hand-made wrong answers, to see each one rejected |
| Audit | Recent decisions, with the time in UTC |
| Eval | The cases and wrong answers checked by code, with a pass or fail |

## How the AI is kept honest

- **Code recomputes the combined availability.** It multiplies the parts in whole parts per million and rounds down after each step. Limit: it handles one chain in series. Replica counts do not change the figure.
- **Two standards can block a design.** Personal data must be encrypted at rest, and a part needs at least 2 replicas. A missed target blocks too. Limit: the rules read flags typed into the case; no real system is inspected.
- **A model's answer is compared with the code's.** The app reads the reply from its first opening brace to its last closing brace. A different figure, blocker list or decision is not shown as the proposal. Limit: a right answer with other braces around it is not read.
- **The page has its own answer to fall back on.** On the two cases that block, if no gateway is set, the call fails, the gateway replies from its offline tier, or the text has no braces, you get the code's answer and a note saying why. Limit: a slow gateway holds the run, and some badly shaped replies, such as a null text or a list inside the blocker list, end in a server error.
- **Recording a decision is simulated.** Limit: the decision call does not check who made the run, so another caller can approve or reject it.

![A wrong proposal rejected, with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/architecture-change-board-gate/docs/after.webp)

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
cd projects/architecture-change-board-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate   # exits 1 if a case fails
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open port 8080 on your machine. To try **Ask the model first** with a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key.

## Technical details

- **Privacy:** the demo has no login and no database. When a gateway is set and you ask the model about a case that blocks, your address (from `x-forwarded-for`, or the connection) goes to it as `x-visitor-id`, with the design.
- **Model call:** the request carries no model name and no key. The model is not asked about the cases that need no change.
- **Display:** availability in the design text is shown to two decimals, so 99.995 reads as 100.00.
- **Run history:** the store is trimmed to 200 runs, after which run ids repeat and a decision can reach the wrong run.
- **Data:** the designs are written for this demo, so the eval tests the rules, not real accuracy.
- **Not included:** parallel or redundant paths, your own designs on the page, user accounts, any change to a real system.
