# FinOps Action Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://finops-action-lake-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud cost team gets new billing rows each day and has to act on them. This desk shows which team
is heading over budget, what caused a sudden spike, which savings are marked verified, and what a proposed
code change will cost.

**Live demo: [finops-action-lake-desk-demo.tanglement.dev](https://finops-action-lake-desk-demo.tanglement.dev)**

All teams, people and billing rows are invented.

![Budgets with a team forecast over its limit, above two cost spikes waiting for follow-up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/finops-action-lake-desk/docs/main.webp)

## Try it

Visitors share the data, so press **Reset demo data** at the bottom first.

1. Press **engineer**, then **Raise budget 10%** on the first team. It is refused (403). Press **finance** and raise it again: the budget goes to $66,000.
2. Under **Anomaly follow-up**, on the first spike press **Assign to**, then **Explain**. The text names the driver and says whether a model or a rule wrote it.
3. Press **Agent: propose action**, then **Approve**. Accepted savings go from $0 to $9,800. In the savings table, press "Mark implemented" and "Mark verified" on R1. Captured savings show $8,330.
4. Under **Pull request cost review**, press **Review the diff**. Eight added GPUs cost $23,944 a month and are blocked. Choose **web-services** and review only `+ sku=cpu-general-hour quantity=1`: it passes.
5. Press **Send with X-API-Key**. One row is accepted and two are rejected with a reason, and the completeness target turns to **missed**. **Send with a wrong key** gets a 401.

## What it does

| Part | What it does |
|---|---|
| Budgets and alerts | Month-end forecast per team, marked on track, near limit or over budget |
| Anomaly follow-up | Finds cost spikes, names the driver and the owner, and tracks each case |
| Optimization tracking and savings capture | Moves a saving from proposed to verified, and counts it as captured only then |
| Pull request cost review | Prices the resources a diff adds and compares them with what is left of the budget |
| Billing lake | Counts day partitions and checks two targets, freshness and completeness |
| Ingest a billing file | Takes rows with an API key and gives a reason for each rejected row |
| Activity | Who changed what, the agent included |

## How the AI is kept honest

- **Code does the money math.** `engine.py` computes forecasts, spike sizes and savings totals. The model receives finished figures. Limit: the page records 85% of estimates as captured, so $8,330 is unmeasured. The forecast repeats the last 7 days, so a fixed spike still raises it.
- **Dollar amounts in model text are checked.** If one is more than about 1 percent off the data, a rule-based text replaces the model's, and the page says so. Limit: percentages, amounts without a dollar sign and the reason given with a proposal are not checked.
- **The agent has three actions to choose from.** `check_proposal` rejects another tool, a saving of another team, and an owner who does not hold the cost. A rule then makes the proposal instead. Limit: approving `tighten_alert` only writes a line under Activity.
- **A person approves before a saving moves.** A proposal waits until someone signed in decides. Limit: the demo sign-in has no password, and both roles may approve.
- **It works without a model.** If no model answers, fixed rules write the text, and it is labelled rule-based. Limit: those texts follow a template and do not know the real cause.

![The agent's proposal for a spike, with its reason, its source and the Approve button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/finops-action-lake-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  P[Upload with API key] --> V[Row checks] --> S[(Store in memory)]
  A --> E[engine.py: forecast, spikes, savings] --> S
  A --> D[devflow.py] --> E
  A --> M[ai.py: prompt and checks] -->|optional| G[Model gateway]
  D-->|optional|G
  M --> H[Person approves] --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | Billing rows in FOCUS column names, held in memory |
| AI | A chat completions gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest, with a stand-in gateway |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/finops-action-lake-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn spend.api:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there are no accounts. Visitors share one store, and a restart brings back the first state.
- **Sign-in:** a token signed with HMAC carries the role and ends after an hour. The upload uses a fixed demo key that is written in the page.
- **Spikes:** a day counts when it is more than 3 standard deviations above a 14-day mean. It checks the last three days and ignores an excess under $300.
- **Reviews:** the diff parser reads lines of the form `+ sku=<sku> quantity=<n>`, not real infrastructure code.
- **AI limits:** the request carries no key and no model name. The gateway chooses the model.
- **Data:** 65 days of rows for four teams, from a fixed seed.
- **Tests:** budgets, spikes, roles, row checks, diff reviews and rejected model replies.
- **Not included:** a real cloud account, storage that survives a restart, and real alerts.
