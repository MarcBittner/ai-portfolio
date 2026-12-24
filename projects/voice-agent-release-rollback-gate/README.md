# Release gate for a voice agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-agent-release-rollback-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A voice agent answers phone calls, and each new version goes to a small share of calls first.
Someone has to decide whether it goes further. This app reads the numbers from that trial and
says promote, hold or roll back. The finished release case proposes no change.

**Live demo: [voice-agent-release-rollback-gate.demo.tanglement.ai](https://voice-agent-release-rollback-gate.demo.tanglement.ai)**

All data is invented.

![A trial report with the verdict and its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-agent-release-rollback-gate/docs/main.webp)

## Try it

1. The first case, **Prompt update slows every turn**, is open. Press **Run it**. You see a rollback from 5% to 0%, the checks, and the rollback steps.
2. Press **Approve (simulated)**. The approval is simulated. Nothing is executed.
3. Press **Healthy canary**, then **Run it**. The verdict is promote, from 5% to 25%.
4. Press **Too few calls to judge**, then **Run it**. The verdict is hold, because 90 calls are too few.
5. Under Bad proposals, press **Promote although latency breached**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Five made-up trial reports, including a finished release with no change to propose |
| Canary stage report | Calls, minutes, and each measure next to its old value and its limit |
| Result | For a trial with a change to judge: the proposal, the checks, the steps, then approve or reject |
| Bad proposals | Five wrong answers written by hand, to try against the checks |
| Audit | The latest 50 approvals and rejections, cleared by a restart |
| Eval | The offline evaluation and its result |

## How the AI is kept honest

- **Code works out the verdict.** A proposed decision is rejected when it differs from the one computed from the four measures and the call count. The limit: the written reason is checked for being short text, not for being right.
- **A thin sample is held.** Below 400 calls, hold is the one decision that passes. The limit: this holds a bad trial too, until more calls arrive.
- **The cited breaches are compared.** The measures a proposal names are checked against the breaches the gate counts, and below 400 calls it counts none. The limit: the gate looks at these four measures and no others.
- **The next stage follows a ladder.** Below 100 percent, a promotion moves up one step of 1, 5, 25, 50 and 100. A rollback goes to 0.

![A wrong proposal rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-agent-release-rollback-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> D[SLO rules in Python]
  A -->|optional| G[Model gateway]
  G --> D
  A --> M[(In-memory runs and audit list)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| State | In memory |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus an offline evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-agent-release-rollback-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to turn on **Ask the model first**.

## Technical details

- **Limits per measure:** p95 turn latency may rise about 15% over the old value. Call completion at most 2 points under it. Handoff to a person at most 3 points over. Tool errors at most 1 point over.
- **Steps:** they are fixed sentences with the release or percentage filled in. The rollback steps name a feature flag, Helm and Terraform. The app runs none of them.
- **Privacy:** there is no login. When a gateway is set, **Ask the model first** sends it the case text of a trial to be judged, with the visitor address the request reports. All visitors share one audit list.
- **Known fault:** after 200 runs since a restart, new runs share one number and overwrite each other, so an approval can land on another visitor's case.
- **Data:** the reports are written into the code. The app reads no call system.
- **Tests:** unit tests, and an evaluation that runs each case and each bad proposal. Because the cases were written for this repository, it tests the rules, not accuracy on real calls.
- **Not included:** real deployment, a database, user accounts.
