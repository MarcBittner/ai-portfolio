# On-call desk for an AI deployment platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-deployment-platform-slo-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer is paged at night and has to work out why an AI service is failing. This app
investigates the page from metrics, deploy events and runbooks, shows its evidence, and waits
for a person to approve any change to production.

**Live demo: [ai-deployment-platform-slo-desk.demo.tanglement.ai](https://ai-deployment-platform-slo-desk.demo.tanglement.ai)**

All services, metrics and events are synthetic, and actions are only simulated.

![An investigation with its steps and conclusion](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-deployment-platform-slo-desk/docs/main.webp)

## Try it

1. Press **1. Investigate a bad release**. The agent finds that errors began just after a new model server was deployed, ignores an unrelated deploy, and lists what it checked. Click an evidence chip to see the data behind it.
2. Press **2. Propose the rollback (waits for approval)**. Press **Try to run without approval**: it is refused. Press **Approve** and the rollback runs in the simulator.
3. Press **3. A page that needs no action**. A short spike paged, and the longer window stayed under its threshold.
4. Press **4. Draft the postmortem** for the page on screen.
5. Press **5. Show the eval**.

## Screens

| Screen | What it does |
|---|---|
| Incident desk | Charts, the agent's steps, the tested causes, proposed actions, audit log and postmortem draft |
| SLO kit | Service tiers, 30-day error budgets and alert rules to copy |
| On-call load | 14 days of synthetic pages, triaged by the same agent |
| Ask the runbooks | Finds the runbook section for a question |
| Eval | Scores on generated incidents and the pass marks |

## How the AI is kept honest

- **Code picks the cause.** Six hypotheses are tested against required and optional checks; if none holds, the answer is to escalate. The model can reword the summary, but it cannot change the cause or the actions.
- **Model wording is screened.** A summary is kept if it contains the exact ID of the affected service or alarm and has no digits that the facts lack. A wrong sentence that passes both, or a number in words, gets through.
- **Changing production waits for approval.** A run of a proposed action that is not approved is refused and logged. There is no sign-in, so whoever has the page can approve, and the run is simulated.
- **A quiet answer is possible.** A short spike or an approved maintenance window ends in no action. This is shown on generated incidents, not real ones.
- **The log is chained by hash.** Proposals, first decisions, simulated runs and refused runs of proposed actions each include the hash before. A new page load starts a new log, and rewriting the last entry or the whole chain goes unnoticed.

![A proposed rollback, approved, with the verified log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-deployment-platform-slo-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Generated telemetry and events] --> A[Investigation agent]
  R[Runbooks] --> A
  A --> C[Conclusion with evidence]
  C -.optional wording.-> M[Model gateway]
  C --> P[Proposed actions]
  P --> H[Person approves]
  H --> S[Simulated run and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script and charts |
| Data | Generated on request, approvals in memory, no database |
| AI | Optional chat completions gateway |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later and bash. Set `LLM_GATEWAY_URL` for model wording.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8032
```

## Technical details

- **Alerting:** the copyable alert rule pages when the 5-minute window burns budget at 14.4 times the allowed rate and the 30-minute window at 6 times. The sample incidents page on a simple limit.
- **Agent:** a fixed sequence of read-only steps. The same incident and seed give the same result.
- **Eval:** six causes with eight seeds each, plus evidence, approval, runbook and retrieval checks. The data generator and the agent were written together, so it is a regression gate and says nothing about real incidents.
- **Runbooks:** 12 sections searched by keyword ranking.
- **Limits:** approvals are kept for 300 sessions and lost on restart. A model reply with an unexpected shape may cause a server error.
