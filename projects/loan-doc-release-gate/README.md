# Release gate for loan documents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-doc-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A release that changes generated loan documents must not reach production on trust. This gate
compares the documents the release makes with the ones production makes, asks for a decision on
every difference, and promotes one environment at a time.

**Live demo: [loan-doc-release-gate.demo.tanglement.ai](https://loan-doc-release-gate.demo.tanglement.ai)**

All releases, loans, people and tickets are made up.

![A comparison showing a finance charge change that no ticket asked for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-doc-release-gate/docs/main.webp)

## Try it

Press **Take the tour**, or:

1. Under **1. Document comparison**, the finance charge changed and no ticket asks for it.
2. Under **3. Promote**, press **Promote to Production**: the gate lists what is missing.
3. Approve or reject each difference, give the approvals, tick **Rollback rehearsed**, and promote to QA, Stage and Production.
4. Set the release date to 2027-01-02. It is in a blackout: only a hotfix with a reason and the IT director passes.

## What it does

| Part | What it does |
|---|---|
| Document comparison | Generates three sample loan packages twice and compares them field by field |
| Readiness | Tickets, IT requests, approvals, dependencies, shared files between releases, rehearsed rollback |
| Promotion | QA, Stage, Production, then the extended environments, in that order |
| Calendar | Blackout days and the hotfix path |
| Environments | Versions per environment, difference from production, parity and rollback |
| Runbook | Versions, rollback target, decisions, approvals and what is still open |

## Tooling

`src/releasegate/ops/promote.sh STATE.json ENVIRONMENT` asks the gate and exits 0 (go), 1 (blocked) or
2 (could not ask). The Jenkins stage and the Rundeck job beside it call that script; the Argo CD
application syncs only when told to. The names in them are placeholders.

The page keeps its state in the browser and the server checks every step against it. It has no
sign-in: names typed for decisions and approvals are not verified.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn releasegate.app:app --app-dir src --port 8080
```
