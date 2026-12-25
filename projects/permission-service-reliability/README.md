# Incident console for a permission service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://permission-service-reliability.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A permission service answers "may this user do this?" for a whole product, so when it is
slow, everything above it is slow. This console helps the person on call find the cause,
see the evidence, and approve a fix before it happens.

**Live demo: [permission-service-reliability.demo.tanglement.ai](https://permission-service-reliability.demo.tanglement.ai)**

All telemetry is generated, and services and numbers are invented.

![An investigation with each explanation checked against evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permission-service-reliability/docs/main.webp)

## Try it

1. Press **1. Investigate a bad deploy**. Six explanations are checked, and one is confirmed: a rollout. Click an E chip to see the query a line cites. A line that reads two metrics cites one.
2. Press **2. Roll it back (needs approval)**. Before you have approved anything, the page tries to execute, is refused, then records an approval and executes a simulated rollback. The audit log shows each step.
3. Press **3. Investigate a false alarm**. A probe fails while real checks stay healthy. The verdict is no action.
4. Press **4. Try a wrong action (blocked)**. It asks for more replicas during a datastore outage, and a pre-check blocks the approval.
5. Press **5. Eval**. A table shows how often the cause was found on generated incidents.

## What it does

| Part | What it does |
|---|---|
| Incident | Picks one of six prepared incidents |
| Investigation | Shows each explanation with its checks, a conclusion and a handoff summary |
| Evidence | Shows the query and result a check cites |
| Error budget | Shows how fast the failure budget is being spent |
| Mitigation | Six proposed fixes; execution needs an approval |
| Timeline | Deploys, config edits and the alert in order |
| Eval | Scores the investigator by cause |

## How the AI is kept honest

- **Code decides the cause.** Six tests read metrics, logs, deploy events and config. The limit: the thresholds are tuned to the generated data.
- **Without a clear winner it escalates.** If an alert has fired and no explanation is confirmed, or the two best score the same, the answer is to hand it to a person. The limit: when two are confirmed and one scores higher, the higher one wins.
- **The later change decides between a deploy and a config edit.** Both are read from the alerting region. The limit: the edit is not required to come before the drop, and an earlier change that acted slowly is not blamed.
- **A change needs a recorded approval.** Execute is refused without one, and an action with a failed pre-check cannot be approved. The limit: there is no sign-in, so any visitor can approve, and execution is simulated.
- **A model writes only the handoff summary.** The check drops commas, then throws away a reply with a group of digits that is not in the computed text. The limit: a wrong time or sign made from the same digits passes, and so do wrong words.

![A pre-check blocking an action that would make the outage worse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permission-service-reliability/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Generated telemetry] --> T[Read-only tools]
  T --> I[Six tests] --> C{Clear winner?}
  C -- no --> H[Escalate]
  C -- yes --> R[Runbook search] --> P[Proposed action, none for a false alarm]
  P --> K{Pre-checks pass?}
  K -- yes --> A[Approval] --> X[Simulated execution]
  I --> S[Handoff summary]
  S -. gateway set .-> M[Model rewording, number check]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Pydantic and Uvicorn |
| Page | One static HTML file with inline SVG charts |
| Data | Incidents rebuilt from a seed, no database |
| Runbooks | Sections ranked with BM25 |
| Model | Optional, through a chat completions gateway |

## Run it

You need Python 3.11 or later with the venv module, and bash.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo
./run.sh serve
```

The server listens on http://127.0.0.1:8037 unless `PORT` is set. No key needed. Set `LLM_GATEWAY_URL` to let a model write the summary; without it the summary comes from fixed text.

## Technical details

- **Data.** Two regions, with series over 120 minutes, logs, traces, deploy events and a comparison of declared and live config. Six kinds of incident.
- **Alerting.** The target is 99.95% of checks succeeding over 30 days. The console marks a page when the burn rate reaches 14.4 on both the last 5 minutes and the last hour. Related Prometheus rules are served at `/api/slo/rules`, with hold times and two further alerts.
- **Eval.** It runs the prepared incidents, generated variants of each kind, and weak saturation cases that must escalate. The generators were written with the investigator, so this guards against regressions and is not a benchmark.
- **Privacy.** A summary request sends the computed facts and an unchecked visitor id to the gateway.
- **Limits.** Approvals and audit entries live in memory, for the 300 most recent sessions. Telemetry is shaped by hand, not recorded. No real cluster is connected.
