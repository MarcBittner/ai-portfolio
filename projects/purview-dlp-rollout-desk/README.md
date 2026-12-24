# DLP rollout desk: from audit to enforcement

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://purview-dlp-rollout-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Shared model gateway](https://img.shields.io/badge/model-small_open_weights-555)

A security engineer who owns data loss prevention has to turn policies that only watch into
policies that stop leaks, without blocking people doing their jobs. This app replays fourteen
days of audit events against each policy setting and says whether it is ready for the next step.

**Live demo: [purview-dlp-rollout-desk-demo.tanglement.dev](https://purview-dlp-rollout-desk-demo.tanglement.dev)**

The people, files and events are invented.

![Coverage by channel and the untuned first policy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purview-dlp-rollout-desk/docs/main.webp)

## Try it

1. Read **Baseline and roadmap**. Then look at **Case evidence to removable media**: precision is 26% and **Promote to Policy tip** is greyed out.
2. Press **Suggest tuning**. Two exceptions are ticked, **Minimum matches** becomes 2 and precision rises to 92%.
3. Press **Promote to Policy tip**. Type a name in **Business owner for exceptions**, then press **Promote to Block with override**.
4. Type a sentence in **Rollback trigger**. The gate to Block still fails on precision. Press **Suggest tuning** again, then **Promote to Block**.
5. Press **Draft user message**, then **Download handoff runbook**, then **Roll back**.

## What it does

| Part | What it does |
|---|---|
| Baseline and roadmap | Nine channels, which have a policy, and an order of work by risk and open leaks |
| Policy tuning | Minimum match count, confidence level and named exceptions |
| Replay | Precision, false positives, leaks not matched, and impact by department |
| Gate | Checks that decide whether the policy can move up one stage |
| User message | The pop-up an employee would see at this stage |
| PowerShell | `New-DlpCompliancePolicy` and `New-DlpComplianceRule` text for the setting |
| Handoff runbook | Owner, exceptions, rollback trigger and triage steps for operations |

## Why it is built this way

- **Code holds the gate.** Precision, interrupted work, missed leaks, a named owner and a rollback trigger are checked in `engine.py`. The thresholds are example values and a real program would set its own.
- **Tuning shows its cost.** Raising the match count removes noise and also lets real leaks slip past, and both numbers sit side by side. The verdicts come from the invented data, where a real program needs a reviewer.
- **Ambiguous work stays ambiguous.** Each policy has a legitimate case that no listed exception covers. For four of the five that keeps the suggestion from reaching Block.
- **A model writes one message, and code checks it.** A draft that quotes a long number, runs past sixty words or gets the outcome wrong about blocking is replaced by a template. The check does not judge tone.

![The gate to Block, with the replay beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purview-dlp-rollout-desk/docs/gate.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser holds each visitor's settings] --> A[FastAPI]
  D[(Invented audit events)] --> E[Replay and gate]
  A --> E
  E --> P[PowerShell and runbook text]
  A --> C[Message check]
  C --> G[Shared model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Page | One static HTML file with plain JavaScript |
| Data | Seeded events generated in `data.py` |
| Model | A shared gateway, with a template fallback |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn dlprollout.api:app --port 8080    # open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-style chat endpoint to have a model write the message.
Without it the template is shown and the page says so.

## Technical details

- **Privacy.** The server keeps no visitor state. Settings, the owner name and the rollback text stay in the browser's local storage and are sent with each request. The model receives the rule name, the data type, the outcome and the owner role, not the typed text.
- **Limits.** The app does not connect to a Microsoft 365 tenant. The PowerShell is generated text that has not been run against one, so review it and try it in a test tenant. Exceptions are written as comments to add by hand.
- **Data.** Five policies over fourteen days, with each event marked leak or legitimate in advance. The replay applies count, confidence and exceptions, not content inspection.
- **Channels without a policy.** Personal email, Copilot and agents, printing and retention appear as gaps with no events behind them.
- **Endpoints.** `GET /health`, `GET /api/policies`, `POST /api/baseline`, `/api/evaluate`, `/api/suggest` and `/api/coach`.
- **Tests.** `tests/test_engine.py` covers the gate, the suggestion search, the baseline, the PowerShell per stage, the message check and the API.
