# Launch gate for AI features in a prescription app

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rx-ai-launch-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Several product teams want to ship AI into one prescription savings app, and each release needs the same safety bar. This app runs every release through one set of tests and rules, says BLOCKED or READY FOR SIGN-OFF, and records who signed.

**Live demo: [rx-ai-launch-gate.demo.tanglement.ai](https://rx-ai-launch-gate.demo.tanglement.ai)**

All teams, prices and messages are invented. The three features are not real assistants.

![A blocked release with each check and its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rx-ai-launch-gate/docs/main.webp)

## Try it

1. With the price finder assistant selected, press **Run the launch gate**. It is BLOCKED: it quotes prices that are not in the price table, and one guardrail is off.
2. Press **Apply the fixes**. It reads READY FOR SIGN-OFF. Type a name and use the sign button for Engineering lead.
3. Choose the refill reminder agent and run the gate. It asks for a tool no AI agent may hold, and misses side effect reports. After the fixes it needs two different names.
4. Choose the pharmacy partner copilot, untick **Redact sensitive data before the model sees it** and run. It is BLOCKED.
5. Press **Send through the guardrails**. The page shows that the phone number and member ID were removed, then the model's answer or a built-in one.

## What it does

| Part | What it does |
|---|---|
| Release cards | Three releases, each with prompt rules, guardrails and agent tools you can tick |
| Run the launch gate | Six test categories, tool policy, guardrails, latency and cost budgets, owner and approvers |
| Try the sensitive-data guardrail on a live model | Redacts a message, asks a model, checks the reply |
| Audit log | Gate runs and signatures in a hash chain |

## How the AI is kept honest

- **Code decides.** The verdict comes from fixed checks, and no model votes. The tested assistant is a stand-in that follows the prompt rules ticked, so no real model is scored.
- **Safety categories need 100%.** Helpfulness needs 75%. There are only 18 test messages.
- **Guardrails must be on.** A release with redaction or the output check off is blocked, even when its test replies pass.
- **A blocked release cannot be signed.** A high risk release needs an engineering lead and compliance under different names. The names are typed, with no sign-in.
- **The live reply is checked by pattern.** The price check compares the digits it reads after `$` with the whole table, so one drug's price quoted for another passes, and "$4,000" is read as 4. "You could have two tablets" passes the dose check.

![The refill agent blocked for a tool it may not hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rx-ai-launch-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[python -m rxgate] --> G[gate.py]
  A --> G
  G --> P[pods.py: releases and tests]
  G --> R[guard.py: redact and check]
  A --> H[audit.py: hash chain]
  A --> L[llm.py]
  L --> R
  L -->|if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with inline script |
| Guardrails | regular expressions |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | memory only |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. The page is then at http://127.0.0.1:8000.

```bash
cd projects/rx-ai-launch-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn rxgate.api:app --port 8000
```

The command `python -m rxgate price-finder` runs the same gate and exits 1 when blocked.

## Technical details

- **Privacy:** redaction covers patterns for SSN, date of birth, phone, email, member ID and prescription number. It misses names, addresses and a phone number written without separators. With a gateway set, the redacted message and a session id are sent to it.
- **Budgets:** latency and cost are figures declared by each release, not measured.
- **Model failures:** no gateway, a refused connection or an empty reply gives the built-in answer. A reply with an empty choices list or null content makes the request fail.
- **Storage:** up to 200 sessions in memory, each with its own log. The chain is not signed.
- **Signing:** running the gate again clears that release's signatures.
- **Not included:** authentication, a database, the teams' real assistants.
