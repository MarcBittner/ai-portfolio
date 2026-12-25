# Regulated release pipeline desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://regulated-release-pipeline-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs software for a healthcare business has to stop bad changes, notice hand edits to
its cloud setup and undo a bad release quickly. This page shows all three on a simulated setup.

**Live demo: [regulated-release-pipeline-desk-demo.tanglement.dev](https://regulated-release-pipeline-desk-demo.tanglement.dev)**

All data is invented and nothing touches a cloud account.

![A blocked change with the failing check and its fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-release-pipeline-desk/docs/main.webp)

## Try it

1. Choose **Terraform makes the patient database public and unencrypted** and press **Run pipeline**. The change is blocked, with the controls and the fix.
2. Choose **Clean change: every check passes** and press **Run pipeline**. It passes.
3. Press **Run drift check**. You get four findings, high severity first. Untick the boxes and run again to see no drift.
4. Choose **Canary: shift traffic in steps** and **Error spike appears at 25% traffic**, then press **Run release**. The check fails at 25% and traffic goes back to the old version.
5. Choose **Blue-green: flip all traffic after smoke checks** and run again. The same fault now reaches all traffic before the rollback.

## What it does

| Part | What it does |
|---|---|
| Compliance checks in the pipeline | Six checks, each with a tool name and mapped controls, and a fix on the failures the samples show |
| Drift against Terraform state | Compares the reviewed state with the simulated live state and says what to do |
| Deploy with blue-green or canary | Moves traffic in steps or in one move, compares new with old, and can roll back |

## Why it is built this way

- **A failing check marks the change as blocked.** The limit: this is a model of a pipeline. Each scenario names which checks fail, no scanner runs, and the release part below does not read this result.
- **Each check is tied to the controls it supports.** The limit: the mapping is written by hand in the code. It is not an audit result.
- **Drift gets a decision, not just a diff.** Each finding says to apply, import or write the value into the code. The limit: the decisions are set per sample edit.
- **A rollback needs a real signal.** The gate rolls back when the new version's error rate is more than 1.0 point worse, or its p95 latency more than 1.25 times the old one, on at least 400 requests. The limit: a canary step with less traffic is let through unjudged, and at the last canary step the old version's figure comes from a single simulated request.

![A canary release that failed its check and rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-release-pipeline-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Pipeline checks by scenario]
  A --> D[Drift compare]
  A --> R[Rollout simulation and gate]
  D --> E[Sample state and hand edits]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| Data | Sample data in the code, no database |
| AI | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/regulated-release-pipeline-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn releasegate.api:app --port 8040   # open http://127.0.0.1:8040
```

## Technical details

- **Checks:** secret scan, dependency risk, Terraform policy scan, bill of materials, image signature and human review. The page shows a sample workflow where the deploy job waits for the gate job.
- **Estate:** six sample resources and four hand edits you can switch on. One of them is a bucket that is not in the state file.
- **Rollout:** canary steps of 5, 25, 50 and 100 percent. Canary traffic figures are generated from a fixed seed, so a run repeats.
- **Endpoints:** `/api/estate`, `/api/pipeline`, `/api/drift`, `/api/rollout` and `/health`.
- **Not included:** real cloud access, real scanners, real traffic, sign-in and stored history.
