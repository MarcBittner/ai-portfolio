# Clinic automation builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-automation-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Clinic staff lose time to the same follow-ups: a missed session, a failed card, a high
screening score. Here a clinic writes "when this happens, do that" in plain English, sees
the steps, and then watches what happens when delivery goes wrong.

**Live demo: [clinic-automation-builder.demo.tanglement.ai](https://clinic-automation-builder.demo.tanglement.ai)**

All clients and events are fictional. Nothing is really sent or charged.

![A drafted rule with its three steps and the result of a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-automation-builder/docs/main.webp)

## Try it

1. The page opens with a missed-session rule already drafted and run. Press **Draft the rule** to ask the model. The line "Drafted by" says who answered.
2. Press **Same webhook delivered three times**. You see one run and each action performed once. Then press **Worker crashes mid-step** and read the log: the text is not sent a second time.
3. Press **Message provider is down**, then **Retry (provider is back)**. The first message says what did not go through. The retry finishes the run.
4. Press **Failed payment**. The card charge waits until you press **Approve**.
5. Press **Something it must refuse**, then **Run the checks** at the bottom.

## What it does

| Part | What it does |
|---|---|
| Describe the workflow | Turns a sentence into a trigger, conditions and actions, and counts how often it would fire |
| Run it, and break it | Duplicate, rate limit, crash and outage cases |
| Reliability checks | Runs the built-in delivery, failure, approval, safety and draft checks |

## How the AI is kept honest

- **The model proposes and code checks the proposal.** A model draft must pass a check of its trigger, condition fields and action types against the list in `catalog.py`. A trigger that differs from the one the fixed rules read in your sentence is rejected too. Limit: that reading can be wrong, the check does not prove the steps match what you asked, and fixed rules can skip part of a sentence.
- **You see the effect first.** Each drafted rule is replayed on 200 made-up events, with counts of firings, actions and approvals. Limit: the events are random, not a clinic's real month.
- **A repeated event or step does not send twice.** A run ignores a second copy of its event, and each step carries its own key. Limit: the provider is a stand-in that drops a repeated key. A real one without that needs a send ledger.
- **A card charge and a chart note wait for a person.** The engine holds these two actions until **Approve** is pressed. Limit: there is no login, so whoever has the page can approve.

![A payment rule held for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-automation-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Builder: refusals, checks, fixed rules]
  D -->|chat request| M[Model endpoint, optional]
  A --> E[Engine: runs, retries, approval]
  E --> P[Stand-in provider]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/clinic-automation-builder
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn automate.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` before you start. The request sends no key and no model name. Without it, fixed rules draft.

## Technical details

- **Refusals:** requests with words such as refund, delete, refill or diagnose are turned down before the model is asked. Other wordings are not caught, but a draft can still only use the listed actions.
- **Retries:** each time a step is run it gets up to four attempts, and **Retry** starts a new count. An outage waits longer each time. A rate limit waits 30 seconds. The clock is simulated, so nobody waits.
- **Privacy:** the text you type can go to the model endpoint.
- **State:** at most 200 run sessions are kept in memory and are lost on restart.
- **Model failures:** a broken or oddly shaped reply can fail the request.
- **Not included:** saving or switching on a rule, real messaging or payments, accounts, a database.
