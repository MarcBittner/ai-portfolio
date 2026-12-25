# Reliability triage agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reliability-triage-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer paged in the night has to gather evidence before touching anything. This agent gathers
it and weighs six possible causes. A change it proposes waits for a person to approve it.

**Live demo: [reliability-triage-agent.demo.tanglement.ai](https://reliability-triage-agent.demo.tanglement.ai)**

All telemetry is generated and fictional, and fixes are only simulated.

![An investigation with its verdict and a proposed rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reliability-triage-agent/docs/main.webp)

## Try it

1. Press **Investigate** with the first alert selected. The verdict is Bad deploy, with the evidence behind it.
2. Press **Approve** on the proposed rollback. A simulated result appears.
3. Press the second alert, then **Investigate**. A log line that addresses the agent is blocked, and a throttle on the noisy tenant is proposed.
4. Press the third alert, then **Investigate**. It finds a planned load test and proposes no change.
5. Under "More incident types", pick the one marked two changes landed and press **Investigate**. It does not choose a cause and marks a simulated page to the incident commander as sent.

## What it does

| Part | What it does |
|---|---|
| Pick a paging alert | Three guided alerts, more incident types and three variants |
| Investigate | Shows each query, the six scores, the verdict and runbook steps |
| Actions | Holds changes for approval; a simulated page is marked sent at once |
| Scorecard | Runs seven incident types in three variants and scores them |

## How the AI is kept honest

- **Code decides the verdict and the action.** Weighted checks score each cause, and the model writes only the hand-off note. The limit: the checks were written for the generated incidents.
- **An unclear case goes to a person.** The agent escalates when the top score is under 0.60 or the top two differ by less than 0.25. The limit: the scores are fixed weights, not probabilities.
- **Log text is screened.** Lines matching a few instruction patterns are left out of the checks. The limit: other wording passes.
- **The hand-off note is checked for some names.** The check looks for a few patterns, such as `cell-` plus a letter. A name it catches that is not in the incident swaps the note for a rules note. The limit: many other names, and wrong numbers, pass.

![A guard step showing the blocked log line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reliability-triage-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Incident generator]
  S --> T[Read tools]
  T --> G[Log guard]
  G --> C[Cause checks]
  C --> P[Proposed action]
  P --> H[Human approval]
  A -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Search | A BM25 ranking written in the project |
| Page | One HTML file with its own script |
| Data | Generated incidents, runs held in memory |
| AI | A chat model behind a gateway, optional |
| Tests | pytest and a scored run |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/reliability-triage-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m triage.evaluate
uvicorn triage.api:app --port 8045   # open http://127.0.0.1:8045
```

Set `LLM_GATEWAY_URL` to have a model write the hand-off note.

## Technical details

- **Data:** two cells and four namespaces with an hour of per-minute metrics, deploys, events and logs, built from the incident type and variant.
- **Actions:** roll back a deploy, revert a config value, move load off a cell, limit a tenant, retune an alert or page a person.
- **Audit:** entries are chained by hash, and the page shows whether the chain verifies.
- **Scorecard:** the data and the checks come from the same project. It shows that the checks match the generated causes, not how they would do on real incidents.
- **Limits:** approving an action executes nothing. There is no sign-in, and a restart clears the runs.
