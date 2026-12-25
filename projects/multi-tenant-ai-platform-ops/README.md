# An on-call assistant for stuck customer setups

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-tenant-ai-platform-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

On a shared platform, a new customer's setup can stall, and someone has to find out why.
This app gathers the charts, logs and recent changes, names the likely cause, points at the
matching runbook section, and proposes a fix that waits for a person to approve.

**Live demo: [multi-tenant-ai-platform-ops.demo.tanglement.ai](https://multi-tenant-ai-platform-ops.demo.tanglement.ai)**

All telemetry, tenants and costs are invented. No real system is touched.

![An investigation with its verdict and evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-ai-platform-ops/docs/main.webp)

## Try it

1. With the first incident loaded, press **2 · Investigate**. You see the agent's steps, a verdict, the hypotheses that lost and the runbook sections.
2. Click an evidence tag in the verdict. The raw log line, deploy or metric behind it appears.
3. Press **Propose this action**, then **Approve (simulated)** or **Reject**. The audit log records the proposal and the decision.
4. Pick the incident marked try 3, the planned load test, and investigate. The answer is that no action is needed.
5. Pick the incident marked try 1, set Variant to 6 and investigate. With the log clues for this incident gone, the agent abstains.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Incident charts, agent steps, verdict, evidence, runbook and fix |
| Tenants & cost | Month-to-date cost for each tenant, with outliers flagged |
| Eval | Accuracy for each incident class on generated incidents |
| How it works | A short description of the steps |

## How the AI is kept honest

A model is optional and only writes the short summary under the verdict.

- **Code decides the cause.** Weighted checks over the telemetry score each hypothesis before any model is called. The limit: the checks were written for these generated incidents.
- **It can abstain.** A weak or exactly tied top score gives an inconclusive verdict and no action. The limit: a confident score can still be wrong on data unlike these.
- **The summary is checked for evidence ids.** An id it recognizes that the verdict does not rest on brings up the template. The limit: other shapes of id pass, and its wording and figures are not checked.
- **A fix waits for a decision.** The server derives it from the verdict and holds it as pending. The limit: there is no sign-in, and the run is simulated.

![The proposed fix and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-ai-platform-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Generated telemetry] --> A[Read-only tools] --> H[Scored hypotheses]
  H --> V[Verdict and evidence]
  V --> R[Runbook search]
  V --> M[Optional summary] --> C[Id check]
  V --> P[Proposed fix] --> D[Approve or reject] --> L[Audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Seeded generators in Python, held in memory |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8080.

```bash
cd projects/multi-tenant-ai-platform-ops
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/python -m platform_ops.evaluate
.venv/bin/uvicorn platform_ops.api:app --port 8080
```

## Technical details

- **Variants:** some variants remove part or all of the decisive log lines.
- **Runbooks:** sections are ranked by a BM25 text search.
- **Eval:** the incidents come from the same generator the agent was written against. It shows consistent logic, not results on real telemetry. The figures are in `eval-report.md`.
- **Cost:** synthetic figures, flagged against the median of the tenant's tier.
- **State:** pending actions and the audit log are shared by visitors, limited in size and lost on restart.
- **Not included:** no sign-in, and no cluster or cloud account is connected.
