# Expense card reconciliation SLO board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://expense-reconciliation-slo-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A card payment service can be up while the books are wrong. This app pages when card
transactions stop reaching the ledger and lets a person run a simulated fix that the rules allow.

**Live demo: [expense-reconciliation-slo-board-demo.tanglement.dev](https://expense-reconciliation-slo-board-demo.tanglement.dev)**

All data is invented.

![The board paging on transactions missing from the ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/expense-reconciliation-slo-board/docs/main.webp)

## Try it

1. The page opens on **Card transactions stop matching the ledger**. Card authorization is quiet, reconciliation is paging, and the check lists transactions missing from the ledger.
2. Press **Run the investigation**. The rules say "matcher stalled", two evidence lines light up and the next commands appear.
3. Press **Roll the Helm release back on GKE**: it is blocked, with the reason. Press **Restart the matcher and let Pub/Sub redeliver**: all 240 sampled transactions match and the result shows the alert at ticket.
4. Press **Write the postmortem** for a summary, timeline, follow-ups, audit log and control table.
5. Pick **Spend checks fail under a month-end spike**, run the investigation and press **Replay the failed requests**. It is blocked because some requests carry no idempotency key.

## What it does

| Part | What it does |
|---|---|
| Pick an incident | Six seeded incidents, from a stalled worker to a two-minute spike |
| Error budget | Objective, burn rates, budget left and alert state for four services |
| Reconciliation check | Finds missing, wrong-amount and double-posted entries |
| Investigate | Rules verdict, model reading, evidence and on-call commands |
| Act | Runs a simulated fix, or says why it is blocked |
| Postmortem | Summary, timeline, hashed audit log and a sample control mapping |
| Check the checker | Re-runs the rules and gate over 48 variants |

## How the AI is kept honest

- **Rules pick the cause, not the model.** The suggested action and the gate use the rules' cause, and a model that disagrees is marked as disagreeing. The limit: the rules read evidence fields written for these incidents, not on real ones.
- **A model reading must name a listed cause.** A reply that names a cause outside the list, or cites no evidence, is shown as rejected. The limit: a cited id that exists passes whether or not it supports the cause, and some malformed replies crash the request.
- **Summary numbers are compared with the facts.** Code looks up the digits of a model's postmortem summary among the facts and writes its own summary when some are missing. The limit: commas are dropped first, so a wrong figure can pass, as can "Nothing was lost."
- **A fix is checked before it runs.** Restart, rollback, failover and scale-out each need their matching cause, and replay is blocked if a failed request lacks an idempotency key. The limit: the approver name is not verified, and two spaces are accepted.
- **A blip gets no action.** If no page was firing when the incident opened, the verdict is transient and each action is blocked, including paging the owner. The limit: the gate does not read the alerts again after a fix.

![A rollback blocked with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/expense-reconciliation-slo-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[sim.py: seeded telemetry]
  S --> L[slo.py and recon.py]
  A --> I[investigate.py: rules]
  I -->|optional| M[Model gateway]
  A --> G[gate.py: allow or block]
  A --> R[record.py: audit and postmortem]
  R -->|optional| M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A gateway at `LLM_GATEWAY_URL`, called on `/v1/chat/completions` |
| Cloud files | Terraform, a Helm chart and generated alert rules under `deploy` |
| Tests | pytest and a seeded regression gate |

## Run it

Needs Python 3.11 or newer. Run from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m reconboard.evaluate
uvicorn reconboard.api:app --port 8080
```

To add a model, set `LLM_GATEWAY_URL` before the last command.

## Technical details

- **Alerts:** a page needs burn of 14.4x over both 1 hour and 5 minutes, or 6x over 6 hours and 30 minutes. A ticket needs 1x over 3 days and 6 hours.
- **Two separate data sets:** the reconciliation table is a one-hour sample of transactions. Burn rates come from simulated request counts, not from that sample.
- **Budget left:** the part of the 30-day window with no data is assumed to have burned at 20% of budget.
- **Model input:** includes the service, alert state, burn rates, evidence and time since errors began; for the summary, the incident facts. Requests carry an incident id, no API key and no model name.
- **Privacy:** there is no login. Incident sessions stay in memory, newest 200 kept.
- **Audit log:** each entry is hashed with the one before it. An entry changed without redoing its hash fails the check. Removing the last entry does not.
- **Cloud files:** the app does not run the Terraform or Helm files. The chart names a placeholder image.
- **Tests:** the gate runs six incidents with eight seeds each, not real ones.
