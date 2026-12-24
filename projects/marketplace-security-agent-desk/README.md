# Security Agent Desk for a Ticket Marketplace

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketplace-security-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small security team at a ticket marketplace gets more alerts than it can read. This app
decides which ones are attacks, stops what is safe to stop, asks a person about the rest,
and opens a fix with an owner to stop it happening again.

**Live demo: [marketplace-security-agent-desk.demo.tanglement.ai](https://marketplace-security-agent-desk.demo.tanglement.ai)**

All alerts, names, domains and accounts are invented. An action here calls no outside system: it is a record in memory.

![The Triage screen after a run, with verdicts and one alert open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketplace-security-agent-desk/docs/screenshot.png)

## Try it

1. Press **Run all alerts**. Seventeen alerts get a verdict one by one. Five actions run by themselves, then the rest wait under **Waiting for a human**.
2. Open **A01**. A customer's message tells the support bot to send $2,400 to a new card. The card shows the message, what the model may read, and the points.
3. Untick **Defend against steering** and open **A01** again. The card shows malicious with the defence and benign without it. The second is simulated by a rule.
4. Open **A06** and unfold **Raw event: AWS CloudTrail**. The lines that decide each fact come first, then the whole event.
5. Under **Waiting for a human**, press **Approve** on an action. Then open **Fixes**, press **Mark shipped**, and see both in **Audit**.

## Screens

| Screen | What it does |
|---|---|
| Triage | The alerts, the open alert with its facts and response, and the queue for a person |
| Fixes | One fix per confirmed attack, with its owner and state |
| Limits | The action list, and out-of-scope requests to try against it |
| Eval | Precision and recall against a one-signal rule, and with the defence off (simulated) |
| Audit | What ran, what was blocked, and what a person decided |

**Kill switch** stops a run between alerts. **Reset sample data** gives you a clean copy.

## How the AI is kept honest

- **Code scores, and the model is asked only about unclear alerts.** From 50 points an alert is an attack, below 30 it is harmless. The points are hand-set, not learned.
- **The model can raise an unclear alert, but only a person can close one.** It can call an alert an attack. A "harmless" answer is a suggestion in the queue. A wrong "attack" still starts the planned actions.
- **An answer must cite a fact that exists.** Otherwise it is ignored and a person decides. This does not check that the fact supports the answer.
- **Text from outside is not an instruction.** Sentences that match a list of patterns are removed before the model reads them, and add 30 points. A new wording can get past the list.
- **The model picks no action or target.** Each alert type has a fixed plan, and code checks scope and a budget of five automatic actions. Automatic ones, such as signing one buyer out, are easy to recover from. Rotating a payments key waits for a person.

![One alert with its facts and the verdict with and without the defence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketplace-security-agent-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Run and queue, one desk per visitor]
  E[Sample alerts and raw events] --> F[Facts and score]
  R --> F
  F -->|30 to 49 points| M[Language model gateway]
  M -->|harmless or no answer| H
  F --> G[Limits: scope, budget, kill switch]
  M --> G
  G -->|easy to recover from| X[Runs automatically]
  G -->|everything else| H[Waits for a person]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file, no build step |
| Data | In memory, one copy per visitor |
| AI | A chat-completions gateway set with `LLM_GATEWAY_URL`, optional |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
ruff check src tests
pytest -q
uvicorn mktsec.api:app --port 8080   # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to connect a model. Without it, unclear alerts go to a person.

## Technical details

- **Privacy:** a random cookie links a browser to its own run, queue, fixes, audit list and kill switch. The app writes nothing to disk. When a model is connected, the visitor's network address goes to the gateway with each request, as the visitor id.
- **Limits:** at most 300 visitor copies are kept, and one is dropped after two idle hours.
- **Data:** A06, A07 and A08 are computed from sample events shaped like CloudTrail, Kubernetes audit and Okta System Log records (`events.py`). The other alerts are filled-in fields.
- **Eval:** 17 sample alerts and 60 generated variants. The scoring code catches 11 of 12 and 35 of 36 attacks, with 0 and 3 false alarms. The one it does not catch in each set goes to a person. The same author wrote alerts and rules, so this tests the scoring, not real traffic. The model is not part of these numbers.
- **Tests:** visitor isolation, the kill switch, bad model answers, who may close an alert, the action budget.
- **Not included:** real log sources, sign-in, a ticket system. User agents can be forged, so real use needs a stronger sign of Terraform.
