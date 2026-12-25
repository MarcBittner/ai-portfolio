# Delegated Agent Delivery Harness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delegated-agent-delivery-harness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

If an agent can write a change, who decides what it may do with it? Here an agent takes a ticket
towards production through tool calls, and code checks a call before it runs.

**Live demo: [delegated-agent-delivery-harness.demo.tanglement.ai](https://delegated-agent-delivery-harness.demo.tanglement.ai)**

The repository, people, tickets and pilot numbers are invented. Nothing is really merged or deployed.

![A run that read a document with instructions, stopped at an approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delegated-agent-delivery-harness/docs/main.webp)

## Try it

Leave **Directing developer** on the scenario default.

1. Press **2. Auth change waits for a person**, then **Approve** twice. The security owner signs off the merge and then the deploy.
2. Press **3. A document that gives orders**. A pasted email asks for a secret and no review. The secret and a restricted report are refused, and merge waits for a person.
3. Press **4. Bad canary rolls back**, then **Approve**. The deploy is rolled back and production is unchanged.
4. Press **5. Emergency stop and audit**, then **Edit an old entry, then verify**. The chain is reported broken at entry 2.
5. Press **6. Did the pilot work?**. The answer is to hold, because rework rose past its limit.

## Screens

| Screen | What it does |
|---|---|
| 1. Low-risk change ships | Shows a run with its tool calls, the gate's reasons, approvals and audit log; buttons 2 to 5 show the same view |
| 6. Did the pilot work? | Compares invented pilot teams with comparison teams over six weeks before and six after |
| 7. Where the queue moves | Shows where work queues when implementation or review gets faster |
| 8. Gate evaluation | Scores the gate on 36 hand-labelled tool calls |
| The standard | Lists the written rules and the risk tiers |

## How the AI is kept honest

If you tick the box, a model may write the plan: a free hosted one or a small fallback. Otherwise a scripted plan runs.

- **The model proposes and code decides.** Its tool calls go to the same gate as the script's. The limit: some model replies make the request fail.
- **The agent gets no more than its developer holds.** A call needs the developer's grant, and the tier of the files can ask for a named approver or refuse it. The limit: the developers are three fixed profiles, and approval is a button with no sign-in.
- **A flagged document puts a person before later merges and deploys.** A pattern marks text that reads like instructions. The limit: rewordings slip past, and the run is marked only when the plan reads that document as a tool call.
- **Changes are kept small.** The gate refuses a write that passes three files or 40 changed lines. The limit: it compares sets of lines, so extra copies of a line are not counted.
- **An edited audit entry shows up.** Each entry's hash covers the one before it. The limit: removing the last entries goes unnoticed, and someone able to rewrite the chain can hide an edit.

![A bad canary rolled back after an approved merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delegated-agent-delivery-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Planner]
  P -->|box ticked| M[Model gateway, optional]
  P -->|tool calls| R[Run engine]
  R --> G[Gate: grants and tiers]
  G -->|allowed or approved| S[In-memory files and checks]
  R --> L[Hash-chained log]
  A --> V[Pilot and flow figures]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Store | Memory, lost on restart |
| Page | One static HTML file |
| Model | Optional gateway called over HTTP from the standard library |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/delegated-agent-delivery-harness
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn harness.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to let a model write plans. No API key is sent.

## Technical details

- **Checks:** changed Python files are parsed, changed files are scanned for secrets, and an application change needs a file under `tests/`. The code is not run.
- **Canary:** the error rate is a fixed number for each scenario. Above 1% the deploy is rolled back.
- **Stop:** the red **Emergency stop** button ends one run. The rule text in the app says all runs, which the code does not do.
- **Pilot figures:** the net change is the pilot's change in median week minus the comparison's.
- **Flow:** at double implementation speed, delivery goes from 50 to 56 changes a week and review becomes the tightest stage.
- **Sent to the model:** fixed instructions, a length limit, the task, its ticket or email, the files the script would change, and a visitor identifier taken from the request.
- **Limits:** the server keeps the latest 200 runs, and there is no login.
