# Clearing platform failover drill

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clearing-failover-drill.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

When part of a trade clearing platform goes down, moving to another region too fast can lose
confirmed orders. This drill lets a team rehearse that choice and see what the client firms
in the failed region lose in allowed downtime.

**Live demo: [clearing-failover-drill.demo.tanglement.ai](https://clearing-failover-drill.demo.tanglement.ai)**

All firms, incidents and figures are invented, and each run is simulated.

![An incident with the gate's decision and its verdict on each proposed step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clearing-failover-drill/docs/main.webp)

## Try it

1. **US East goes dark during market hours** is selected. Press **Ask the agent for a plan**. The gate decides on failover and marks the proposed steps.
2. Press **Approve and run (simulated)**. The error budget report shows 30.1 minutes of impact and 3 of 4 firms over budget, against 53.4 minutes with no action.
3. Press **Write the review** for a short summary of the run.
4. Press **Outage while the database replica is far behind**, then **Ask the agent for a plan**. The gate keeps the database where it is and goes read-only.
5. Press **EU West outage, EU client records must stay in the EU**, open **Change the conditions**, set **Failover target** to `us-east-1` and ask again. The region move is blocked for data residency.

## Screens

| Screen | What it does |
|---|---|
| Run a drill | Pick an incident, review the plan, approve or reject it, read the budget report and the review |
| Infrastructure code | Shows reference Terraform and Argo CD files. The app applies none of them |
| Eval | Runs the gate against hand-labelled incidents with a reckless plan |

## How the AI is kept honest

- **The proposal does not decide what runs.** Code builds the plan from runbook rules, whatever the proposal says. The limit: the model's one-line reason is shown unchecked and can be wrong.
- **A replica more than 5 seconds behind, or a target in another geography, blocks the region move.** So does a target without enough capacity, even when scaled. The limit: these are numbers in the scenario, some of which you can edit, not measurements.
- **The plan runs only after someone presses approve.** A later second approval of the same run is refused. The limit: there is no sign-in, and the approver name is not checked against anyone.
- **Each run keeps a hash-chained change record.** The chain is checked when an approved run closes. The limit: it is held in memory, it is not signed, and the written review is not part of it.

![The error budget report after an approved run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clearing-failover-drill/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> AG[agent.py]
  AG -->|optional| G[Model gateway]
  A --> GT[gate.py]
  A --> BU[budget.py]
  A --> C[change.py record in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Model | Optional gateway set by `LLM_GATEWAY_URL`; the code names no model |
| Reference files | Terraform and Argo CD, in `deploy/` |
| Tests | pytest, plus the eval in `evaluate.py` |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/clearing-failover-drill
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m clearingdrill.evaluate
uvicorn clearingdrill.api:app --port 8080   # then open http://localhost:8080
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` with no key or model name. Without it, runbook rules write the proposal and a template writes the review.

## Technical details

- **Error budget:** a 30-day window of 43,200 minutes, times the share the service level allows to fail. Impact is minutes weighted by the share of requests failing, plus a fixed penalty for a needless region move.
- **Fixed assumptions:** detection, approval and step times are set in the code. Reconciliation is a timed step before traffic moves; no ledger is compared.
- **Plan order:** page the commander, freeze deploys, then either roll back, go read-only, or promote, replay, reconcile and shift traffic, scaling first when the target needs it.
- **Comparison:** the report also scores doing nothing and failing over without checks. The checked plan does not win on impact in each case: on the EU outage with its default target, the unchecked one scores lower.
- **Eval:** it scores the gate, not the quality of the model.
- **Privacy:** visitors are not signed in. With a model, the incident signals, run figures, names of firms over budget and the visitor's address go to the gateway.
- **Data:** regions, firms and incidents are written in `world.py`. The app keeps the latest 200 drills until restart.
- **Not included:** no cloud account is touched and no database is used.
