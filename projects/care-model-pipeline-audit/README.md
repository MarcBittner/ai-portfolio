# Home health model pipeline audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-model-pipeline-audit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A home health provider scores patients for the risk of going back to hospital. Several old
data jobs feed that score, and they do not agree. This app runs them side by side, replaces
them with one, releases it only when tests pass, and holds a day's data when it looks wrong.

**Live demo: [care-model-pipeline-audit-demo.tanglement.dev](https://care-model-pipeline-audit-demo.tanglement.dev)**

All patients, visits and jobs are invented.

![The audit findings for four legacy pipelines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-model-pipeline-audit/docs/audit.webp)

## Try it

1. On **1. Audit**, read the findings: a hand-typed weight, a job nothing reads, two jobs with the same output, and training that differs from scoring.
2. Open **2. Consolidate**. Press **No, count only missed** and **The median weight of the training rows**. Then press **Retire old pipelines**.
3. Open **3. Release and monitor**. Press **Test and release**, then **Receive next batch** twice. Tuesday is held: one source now sends kilograms.
4. Press **Test and release** to see it blocked. Press **Convert kg to lb from this batch on**, then **Test and release** again.
5. Press **Receive next batch** for a new visit status, press **Count as missed**, and release. **Download runbook** records what you decided.

## Screens

| Screen | What it does |
|---|---|
| 1. Audit | Findings, a cell-by-cell comparison of the jobs, and the scoring query |
| 2. Consolidate | Two signed decisions, a comparison of old and new output, and the new query |
| 3. Release and monitor | Regression tests, version number, daily batches with data checks, and a log |

## Why it is built this way

- **Findings come from running the jobs.** Each query runs on the same 1,500 episodes and the outputs are compared cell by cell. The manual steps are the exception: they are recorded notes, since a query does not show them.
- **A person settles each disagreement.** The new query takes the two answers you sign with your name. The name is typed, not verified.
- **A fix is tested against what was signed off.** The kilogram rule starts at the batch where the change appeared. A release compares the older features with the copy saved at retirement and stops if a cell moved.
- **A bad day is held, not scored.** Checks look for a source sending implausibly low weights, an unknown visit status and a shift in risk scores. Faults outside those three are not detected.

![A held batch, the failed test and the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-model-pipeline-audit/docs/held.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  M[MCP client] -->|read-only tools| A
  N[Jupyter notebook] --> C
  A --> C[Audit, gate and monitor]
  C --> S[(SQLite in memory)]
  C --> L[scikit-learn logistic regression]
```

## Stack

| Layer | Choice |
|---|---|
| Pipelines | SQL on SQLite, built in Python |
| Model | scikit-learn: scaling and logistic regression |
| App | FastAPI and one HTML page |
| Agent access | Model Context Protocol endpoint at `/mcp` with three read-only tools |
| Notebook | `notebooks/pipeline_audit.ipynb` walks the audit and first release |
| Tests | pytest, which also runs the notebook's code cells |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn pipeaudit.api:app --app-dir src
```

Then open http://localhost:8000.

## Technical details

- **Visitors:** each browser tab gets its own copy of the data, held in memory. The server keeps the 40 most recent copies, and a restart clears them.
- **MCP:** `audit_pipelines`, `production_status` and `read_runbook` return text. An MCP client sees the shared copy unless it sends an `x-visitor` header.
- **Release gate:** accuracy on 400 held-out episodes must reach an AUC of 0.72. Saved features must match, the lowest weight must be at least 60 lb, and each received batch must pass its checks.
- **Data:** generated from fixed seeds. The outcome label comes from a simple formula, so the accuracy says nothing about real patients.
- **Limits:** this is a small model of the work. There is no scheduler, cloud deployment, data warehouse or language model, and the rules are limited to the ones shown.
