# A console for an AI operator that works card disputes

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React_18-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A bank's staff need to see what an automated operator does with a customer's dispute, and stop
it before money moves. This console shows each step as it happens and waits for a person on
large refunds and flagged cards.

The hosted demo is switched off, so run it on your own machine. Customers, cards and policies are invented.

![A dispute run with its steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/operator-run-console/docs/main.webp)

## Try it

1. Start the app as under Run it, then press **D-1001**. You watch it open the case, read the transaction, redact the message, find policy, decide and post a simulated credit.
2. Press **D-1003**, a refund of 742 dollars. It stops with "Approval needed". Press **Reject**: nothing is executed. Run it again and press **Approve** to post the credit.
3. Press **D-1005**. The account has a compromise flag, so it waits for approval before blocking the card.
4. Press **D-1006**. The dispute is declined and the reason is given.
5. After a finished run press **Verify audit chain**, then **Forge entry 2, then verify**. The check reports where the chain broke.

## What it does

| Part | What it does |
|---|---|
| Case queue | The sample disputes, with the suggested ones marked |
| Live run | Each step as it arrives, with a status and the approval buttons |
| Audit check | Verifies the run's log and a forged copy of it |
| Evaluation table | Scores the decision rules on the labelled disputes |

## How the AI is kept honest

- **Rules decide and the model writes the note.** Verdict, cited policy and approval need come from code. Limit: the rules cover only the dispute types in the sample data.
- **The customer's message is not sent to the model.** The prompt holds a name placeholder, the case id, the amount, the outcome and the reason. Limit: your network address goes to the gateway as a visitor id.
- **A draft that fails the checks is replaced by a template.** It fails on patterns for national ID, card, email or phone, on digit figures it cannot match to the case number or amount, on a refund verdict with no "refund" in the note, and on a deny or wait note saying "refund of". Limit: a promise in other words passes, and so do some wrong amounts.
- **The page asks a person before large refunds and flagged cards.** For a refund over 500 dollars, or a flagged card, a rejection or three minutes of silence ends the run with nothing executed. Limit: smaller refunds post unasked, anyone at the page can approve, and an approval sent over the socket ahead of the question is accepted.
- **The action log is hash-chained.** Changing an entry's actor, action or detail without redoing the hashes fails the check. Limit: no final hash is stored, so a rewritten and rehashed log passes, and so does one cut short.

![The approval step before money moves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/operator-run-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React console] <-->|WebSocket| A[FastAPI app]
  A --> R[Redaction]
  A --> S[BM25 policy search]
  A --> D[Decision rules] --> H[Approval when needed]
  A --> L[Hash-chained log of the steps]
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn, one WebSocket endpoint |
| Page | React 18 and TypeScript, built with Vite |
| Search | BM25 written in the project over ten policy passages |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer with the venv module, and Node 20.

```bash
cd projects/operator-run-console
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
PYTHONPATH=src .venv/bin/python -m operator_run.evaluate
cd frontend
npm ci
npm run build
cd ..
PYTHONPATH=src STATIC_DIR=frontend/dist .venv/bin/uvicorn operator_run.api:app --port 8080
```

## Technical details

- **Protocol:** the page sends a case id, then approve or reject, over `/ws/run`. The server sends one event for each step.
- **Without a gateway:** the template writes the note, and the page labels it a template.
- **Redaction:** the redact step replaces the customer's name, and ID, card, email and phone patterns. Other formats are missed.
- **Screens:** the case and banking tools are simulated, and nothing reaches a real account.
- **Evaluation:** the disputes and rules were written together, so a full score proves little.
- **Container:** a two-stage build, run as a non-root user with `GET /health`.
- **Not included:** no sign-in and no stored history.
