# Installing an AI agent at a customer and fixing what breaks

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent that works on a laptop can still fail at a customer, where sign-in, network rules and
business systems differ. This demo installs one into a sample environment, breaks it on purpose,
then shows where it failed, why, and what to tell the customer.

The hosted demo is switched off. Run it on your own machine with the commands under Run it.

All customers and data are invented.

![A failed run with its diagnosis and customer update](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-onsite-rollout-desk/docs/main.webp)

## Try it

1. Open the local page, keep the first environment and press **2. Install and run**. The agent finds why an order is late and drafts a ticket, step by step.
2. In the second list pick "IdP renamed the groups claim" and press **Break it and run**. The run fails at the identity layer.
3. Read the diagnosis, the step it rests on and the customer update, then press **Apply fix and rerun**.
4. Pick "Ticket system rejects writes (unplanned)" and break it. No rule covers it, so the desk says so and asks for escalation.
5. Press **Break and fix every site** to run the regression gate.

## What it does

| Part | What it does |
|---|---|
| Pick the environment | Cloud, on-premises or hybrid, each for a sample customer |
| Install and run | Verifies a signed token, then calls sample CRM, warehouse and ticket systems |
| Break something | Injects one of eight faults and reruns |
| Diagnosis | A rule maps a known error code to a cause and a fix |
| Hand-off to the customer | A deployment manifest and an integration guide built from the same settings |
| Regression gate | Breaks each environment with each fault and checks the diagnosis |

## How the AI is kept honest

- **Code picks each step.** A fixed workflow decides which tool runs next. The limit: this is a fixed procedure and not an autonomous agent.
- **The customer update is checked.** A model draft is replaced by a template if it does not end in a full stop or exclamation mark or has a run of digits the note lacks. The limit: a number spelled out passes.
- **Not knowing is an answer.** A failure with no rule is marked unknown, with advice to escalate. The limit: rules match on error codes, so a new cause behind a known code gets the old diagnosis.
- **Rights come from the token.** A tool does not run unless the verified token holds its scope. The limit: the identity provider is a stand-in inside the app, with demo keys written into the code.

![The regression gate results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-onsite-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Agent run]
  R --> I[Token check]
  R -->|step question| M[Model gateway, optional]
  R --> S[Sample CRM, warehouse, tickets]
  R --> D[Diagnosis rules]
  D -->|draft update| M
  A --> H[Manifest and guide]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Page | One static HTML file |
| State | None kept on the server: the page sends the environment, faults and fixes with each run |
| Model | Optional |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn rollout.api:app        # http://127.0.0.1:8000
python -m rollout.evaluate     # the regression gate
pytest -q
```

Set `LLM_GATEWAY_URL` to turn the model on. Without it the workflow runs on its own and the update
comes from a template.

## Technical details

- **Trace:** each step is recorded with its layer: identity, infrastructure, integration, orchestration or ai. The diagnosis gives the id of the failed row.
- **Tokens:** signed with HMAC and checked for key id, signature, audience and expiry, against a fixed clock. A real identity provider is not used.
- **Faults:** rotated key, renamed claim, blocked model endpoint, renamed CRM field, slow warehouse, low step limit, cut tool results and a rejected ticket write. The last has no rule on purpose.
- **Fixes:** a fix changes settings for the next run of this browser page. Nothing is changed in a real system.
- **Privacy:** with a model address set and **Ask the live model** ticked on the page, finished step names, the failure note and the visitor's network address can be sent to it. All three environments call the same model, the on-premises one too.
- **Manifests:** Compose for on-premises, Kubernetes for the others. They are examples and are not applied anywhere.
- **Tests:** they cover clean installs, the faults, the gate, signature and expiry checks, a wrong model proposal, the update check and the API.
- **Limits:** the faults are the ones written for this demo, so a passing gate says nothing about unseen outages.
