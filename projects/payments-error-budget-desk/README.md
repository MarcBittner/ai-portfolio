# Payments error budget desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payments-error-budget-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When card payments start failing, the on-call engineer has to find the cause fast without making it worse. This app tracks each payment service's allowance for failure, investigates the incident and lets an action run after a named person approves it.

**Live demo: [payments-error-budget-desk.demo.tanglement.ai](https://payments-error-budget-desk.demo.tanglement.ai)**

The services, telemetry and incidents are invented, and production actions are simulated.

![The desk with a paging service and the investigation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-error-budget-desk/docs/main.webp)

## Try it

1. The page opens on an incident called "Authorization errors after a release". Card authorization is paging.
2. Press **Run the investigation**. The rules give a verdict, the model gives its own, and the cited evidence lights up.
3. Press the failover button. It is blocked, with the reason. Then press the rollback button: it runs, and the 5-minute burn rate drops.
4. Press **Write the postmortem** to get the timeline, follow-ups, an audit log and the controls each entry supports.
5. Pick the other incidents. A deploy near a processor outage is not blamed for it, and a two-minute spike pages nobody.

## What it does

| Part | What it does |
|---|---|
| Pick an incident | Five seeded incidents. |
| SLOs and error budget | A target, burn rates and budget left for each service. |
| Investigate | A rules verdict and, with a gateway, a model's own answer. |
| Act | Actions that pass the gate run as simulations after approval. |
| Postmortem and control evidence | Timeline, follow-ups, a chained audit log and control mapping. |
| Check the checker | Scores the rules and gate on seeded variants. |

## How the AI is kept honest

- **The model does not set the verdict.** Code computes the burn rates, picks the cause and runs the gate. A model that disagrees is shown as disagreeing and the rules stand. Limit: the rules were written for these sample incidents.
- **Summaries are checked for new digits.** A summary is compared with the facts before it is shown as the model's. Limit: numbers written as words and the reason shown with the investigation are not caught.
- **Actions pass a fixed gate.** A rollback needs the rules to blame a release without an irreversible migration, and a replay is refused if failed requests lack an idempotency key. Limit: the approver name is typed text, not a sign-in.
- **Audit entries are chained by hash.** Each entry records the hash of the one before it. Limit: the chain lives in memory and can be rebuilt by whoever runs the server.

![The postmortem after a blocked failover and an approved rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-error-budget-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Burn rates from seeded telemetry]
  S --> I[Rules investigation]
  I -. second opinion .-> M[Model gateway]
  I --> G[Action gate]
  G --> R[Simulated action]
  R --> L[Audit log and postmortem]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Model | An optional chat-completions gateway |
| Storage | In memory |
| Tests | pytest, and an eval of seeded variants |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/payments-error-budget-desk
pip install -e ".[dev]"
pytest -q
python -m paydesk.evaluate
uvicorn paydesk.api:app --port 8080     # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a model gateway to get model text. Without it the page says no model answered.

## Technical details

- **Alerts:** burn rates of 14.4x over an hour and 5 minutes, 6x over 6 hours and 30 minutes, and 1x over 3 days and 6 hours.
- **Infrastructure files:** `deploy/rules.yaml` is generated from the service targets, and a test keeps them in step. A Terraform file and a canary manifest are included and not applied.
- **Controls:** the mapping to audit controls is illustrative, not an audit opinion.
- **Privacy:** incident sessions live in memory, up to 200. With a gateway set, facts from the sample incidents are sent to it.
- **Eval limit:** the variants were written alongside the rules, and it checks the cause, the paging decision and blocked actions. It says nothing about real incidents.
