# Region Failover Budget Drill

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://region-failover-budget-drill.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A sign-in service runs for many customers from several cloud regions, and one region stops
working. This drill lets a model propose the recovery, lets fixed rules decide which steps
may run, waits for approval, and shows what the outage cost the customers in that region.

**Live demo: [region-failover-budget-drill.demo.tanglement.ai](https://region-failover-budget-drill.demo.tanglement.ai)**

All customers and incidents are invented, and every run is simulated. No cloud account is touched.

![The rules' verdict on each proposed recovery step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/region-failover-budget-drill/docs/main.webp)

## Try it

1. "US East goes dark" is already selected. Press **Ask the agent for a plan** and wait for the answer.
2. Read the verdict on each step, then press **Approve and run (simulated)**. A table shows the error budget of each customer in the failed region, and another compares the plan with doing nothing and with failing over unchecked.
3. Press **Write the review** for a short summary.
4. Pick "Outage while the database replica is far behind" and ask again. The rules keep the database where it is.
5. Pick "EU West outage", open **Change the conditions**, set **Failover target** to us-east-1 and ask. The move is refused because of data residency.

## Screens

| Screen | What it does |
|---|---|
| 1. Run a drill | Pick an incident, change conditions, get a plan, approve or reject it, read the costs and the change record |
| 2. Infrastructure code | Reference Terraform and an Argo CD file, shown as text |
| 3. Eval | Checks the rules against hand-written answers for each incident, using a reckless plan |

## How the AI is kept honest

- **The rules choose what runs.** The plan that runs holds the steps the rules require, in runbook order. A step the model adds or forgets does not change it. The limit: approval takes any name of 2 to 60 characters, with no sign-in.
- **Deleting the old primary stays out.** The plan that runs never holds it. The limit: everything here is a simulation, so nothing is protected outside it.
- **A move needs a region that is down.** At least two outside probes must fail and logins must fail at 40 percent or more. A log line that gives orders cannot change that. The limit: the two thresholds are fixed guesses.

![The error budget report after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/region-failover-budget-drill/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> M[Model proposes steps]
  M --> G[Rules decide the plan]
  A -->|approval| T[Simulated timeline and budgets]
  G --> T
  T --> R[Model writes summary]
  R --> N[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| State | In memory, the last 200 drills |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Infrastructure reference | Terraform and Argo CD files, not applied |
| Tests | pytest and an evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/region-failover-budget-drill
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
python -m regiondrill.evaluate
uvicorn regiondrill.api:app --port 8080   # http://127.0.0.1:8080
```

Without `LLM_GATEWAY_URL` set, fixed runbook rules write the plan and a template writes the summary.

## Technical details

- **Budget:** a 30-day window, with targets of 99.99, 99.95 and 99.9 percent. Cost is minutes weighted by the share of requests failing, plus a flat 12 minutes for moving away from a region that is not down.
- **Times are assumed:** detection, approval and each step take fixed minutes written in the rules, not measured ones.
- **Privacy:** with a gateway set, the incident signals, log lines included, and the computed results are sent to it, with the visitor's address. The incidents are invented.
- **Change record:** each drill keeps a record chained by hash, checked once when an approved drill closes.
- **Not included:** sign-in, a database, and any call to a cloud provider. The eval scores the rules, not the model.
