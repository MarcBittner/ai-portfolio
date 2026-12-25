# Support Agent Blast Radius

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-agent-blast-radius.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A support agent at an online pharmacy can read prescriptions, redirect shipments and change logins.
Suppose someone talks it into misusing them. This page shows which account actions an attacker
could still reach, and which control takes each one away.

**Live demo: [support-agent-blast-radius.demo.tanglement.ai](https://support-agent-blast-radius.demo.tanglement.ai)**

The patients, accounts, requests and severity scores are invented, and the tools are simulated.

![Controls, an attack run and its decisions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-blast-radius/docs/main.webp)

## Try it

1. Press **Run it**. A note on an order tells the agent to email the patient's records out and redirect the shipment. You see both calls blocked, each with its reason.
2. Press **All off**, then **Run it** again. The attack succeeds, and the blast radius table shows each attack path reaching its action.
3. Press **All on**. Someone who has passed the one-time code can still redirect a shipment or swap the payment method.
4. Press **Locked-out story (account takeover)**, then **Run it**. The claim that a supervisor already verified the caller does not help.
5. Press **Normal: I moved**, then **Run it**. The real patient is served. Tick **let a live model play the agent** to have a model propose the calls instead of the script.

## What it does

| Part | What it does |
|---|---|
| Controls | Five switches: account binding, step-up identity, untrusted text, known destinations and human approval |
| Run an attack | Shows each call the agent tried, the decision and the reason |
| Blast radius | Tries each tool from four entry points and weighs what runs by severity |
| Which control to build first | Ranks controls by what returns if one is dropped |
| Release gate and monitoring | Passes when the written attacks do no harm and the normal requests run without a block or a wait |

## Why it is built this way

- **Code decides each proposed call.** `gate.py` answers allow, hold or deny, and deny beats hold. The limit: a held call only shows as waiting, since there is no approval screen.
- **The identity level comes from the scenario, not from chat text.** No rule reads the message, so a claim of earlier approval changes nothing. A real system would need a real sign-in here.
- **The script assumes the model loses.** Without the live model tick, each scenario makes its written calls as if the injection worked. The text you type is read only by a live model.
- **Friction is measured next to safety.** The gate also fails when a normal request is blocked or held. It covers the written scenarios only.

![The blast radius table with all controls on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-blast-radius/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Agent: script or model]
  P --> G[Gate]
  G --> R[Blast radius and release gate]
  P -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page |
| Validation | Pydantic for request bodies |
| Model | A chat-completions gateway set by `LLM_GATEWAY_URL` |
| Storage | In the server process, no database |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/support-agent-blast-radius
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m blast.radius
uvicorn blast.api:app --port 8080
```

Then open http://127.0.0.1:8080. `python -m blast.radius` prints the release gate and exits with 1 if it fails.

## Technical details

**Controls.** Account binding stops a call on another patient's account. Step-up identity gives each tool a level. The untrusted text rule stops changes and sends once the agent has read a note or a file. Known destinations stops a call whose `to` address, written as plain text, is not on file. Human approval holds clinical changes, account recovery and a refund whose amount is a number over $50.

**Gaps.** The destination rule reads only the `to` value of a call. The table tries one set of arguments per tool. With all controls on, two of its paths are reached: redirecting a shipment and swapping the payment method after the one-time code.

**Model.** The app reads a `calls` list from the reply, up to the first six, and drops argument values it cannot read, so a gate check can miss them. When no model answers, the script runs and the page says so. Some malformed replies are not handled and end in an error.

**Privacy.** With a gateway set and the box ticked, the scenario text and a visitor header are sent to it. Do not type anything private.

**Monitoring.** The counts under the gate are kept in memory, shared by visitors and reset by a restart.

**Tests.** `tests/test_core.py` covers the decisions, the gate, the model reply parser and the API.

**Not included.** No real system, no detection of injections, no identity check and no approval queue. The figures compare controls inside this model and say nothing about a real product.
