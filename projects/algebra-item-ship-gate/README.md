# Algebra Question Ship Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://algebra-item-ship-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A course team writes algebra practice questions in bulk, some with AI. A wrong answer key in
front of a learner costs trust. This app tests each version of the question writer against
limits and says ship or hold.

**Live demo: [algebra-item-ship-gate.demo.tanglement.ai](https://algebra-item-ship-gate.demo.tanglement.ai)**

All learners and events are invented.

![A first prototype held back with the rejected questions listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/algebra-item-ship-gate/docs/main.webp)

## Try it

The demo may sleep when idle. Give it a few seconds to start.

1. Press the "Benchmark v1-templates" button. It says HOLD: only 0.4833 of 120 items pass the checker, and examples with their faults are listed.
2. Press the "Benchmark v2-templates" button. It says SHIP.
3. Press the "Benchmark v2-model-wording" button. A model writes story problems. The verdict depends on that run, so read which limit failed.
4. Press **Struggling learner**, then **Confident learner**. The second gets a harder question.
5. Press **New screen slows learners**. The drift check raises an alarm and advises a rollback.

## What it does

| Part | What it does |
|---|---|
| Benchmark a candidate and decide what ships | Measures quality, reliability, latency and cost against editable limits |
| Personalize the next item from mobile signals | Picks the skill whose predicted chance of a right answer is nearest 70%, within rounding |
| Monitor after release | Compares response times with the training set |

## How the AI is kept honest

- **The checker does not trust the answer key.** It puts the key and each choice back into the equation in exact fractions. It covers the four equation forms this app writes.
- **Model wording has a narrow check.** The reply must hold the same digit strings as the equation, ignoring repeats, and be at most 420 characters. Minus signs, operations and meaning are not checked, so a story can still be wrong.
- **A failed model request counts.** Rejected or unanswered wording lowers reliability and the plain equation is used. A badly formed reply from the gateway can fail the run. A run tries 4 items.
- **The verdict is a written rule.** Each measure is compared with its limit, and one failure means hold. You can change the limits in the page.

![Story problems from a model, with rejected replies named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/algebra-item-ship-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> G[gate.py: benchmark and decide]
  G --> I[items.py: write and check]
  G --> W[wording.py] --> M[Model gateway, optional]
  A --> L[learner.py: next item and drift]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page |
| Learner model | Logistic regression written in the project |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/algebra-item-ship-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn shipgate.api:app     # http://127.0.0.1:8000
```

To add model wording, set `LLM_GATEWAY_URL` to the base address of a gateway that needs no key and picks the model itself.

## Technical details

- **Skills:** one-step, two-step, variables on both sides, and distribute then solve.
- **Drift:** population stability index on seconds to answer. 0.1 or more is watch and 0.25 or more is alarm.
- **Learner test:** on 1,000 synthetic events, AUC is 0.805 with skill and difficulty only, and 0.875 with mobile signals added.
- **Cost:** tokens times an assumed price of $0.0006 per 1,000.
- **Caching:** a benchmark run is reused for ten minutes.
- **Privacy:** the learner values you type are used for one request and not saved.
- **Not included:** real learner data, sign-in and a saved question bank.
