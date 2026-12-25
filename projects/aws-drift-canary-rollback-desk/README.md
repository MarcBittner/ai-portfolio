# Drift check and safe rollout desk for AWS

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-drift-canary-rollback-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running systems on AWS has two daily worries. Someone changed something by hand, so
the servers no longer match the written plan. Or a new version goes live and misbehaves.
This app shows a check for the first and a careful release with rollback for the second.

**Live demo: [aws-drift-canary-rollback-desk.demo.tanglement.ai](https://aws-drift-canary-rollback-desk.demo.tanglement.ai)**

All resources and traffic are invented. Nothing touches an AWS account.

![Drift check listing four hand edits with a suggested action for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-drift-canary-rollback-desk/docs/main.webp)

## Try it

1. Press **Run drift check**. The result reads "4 findings": database backups cut from 14 days to 1, SSH open to the internet, a bucket nobody put in code, and a node group scaled by hand.
2. Untick the four boxes and press **Run drift check** again. It reads "No drift".
3. Choose **Canary: shift traffic in steps** and **Error spike appears at 25% traffic**, then press **Run release**. The release passes 5%, fails at 25%, and the page reads **ROLLED BACK AUTOMATICALLY**.
4. Choose **Blue-green: flip all traffic after smoke checks** and press **Run release**. The same fault now reaches 100% of traffic before it is caught.
5. Choose the canary again with **Small error increase, too little traffic to prove it**. The release is promoted and the page prints a warning.

## What it does

| Part | What it does |
|---|---|
| Drift check | Compares a written state with a simulated live copy, sorts findings by severity and prints plan lines |
| Action | Says apply to revert, import into state, or codify in the module |
| Strategy and release | Picks canary or blue-green, and what is wrong with the new version |
| Gate timeline | Shows the release line by line, with the checks behind each gate decision |
| Runbook | Lists what to do after the release, including a failed one-way database change |
| Definition | Shows an Argo Rollouts canary, or a Terraform listener rule for blue-green |

## Why it is built this way

- **Each finding comes with a decision.** A harmful change is reverted, a wanted one goes into the module and an unknown resource is imported. Limit: the decisions are written by hand for the four simulated edits, not worked out from the difference.
- **The canary is judged against the old version.** Each step compares error rate and p95 latency with traffic on the old side. Limit: at 100% there is no old traffic, so the baseline is one request; blue-green uses a fixed baseline.
- **A canary step under 400 requests does not roll back.** It moves on with a note. Limit: the 5% step has 300 requests, so the page reads "Gate passed at 5%" even when the error check shows FAIL.
- **A failed step sends traffic back without a button press.** The run stops and adds a line at 0% on the new version. Limit: this is a simulation, so no real traffic moves.

![A canary release failing its error check at 25 percent and rolling back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-drift-canary-rollback-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Drift check]
  E[Invented estate] --> D
  A --> R[Rollout simulation and gate]
  R --> M[Runbook and definition]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| Data | Python dictionaries in `estate.py`, no database |
| Release simulation | `rollout.py`, with seeded random numbers |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aws-drift-canary-rollback-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn rollwatch.api:app --port 8040
```

Then open http://localhost:8040.

## Technical details

- **Estate:** six managed resources in the network, data and cluster modules, and four hand edits that can be switched on or off.
- **Canary steps:** 5, 25, 50 and 100 percent. Blue-green first runs smoke checks on the new side with no user traffic, then flips to 100 percent.
- **Gate:** a step fails when it has at least 400 requests and the error rate is more than 1.0 point worse, or p95 latency more than 1.25 times slower. The comparison is in floating point, so a gap of exactly 1.0 point can fail.
- **Rough edge:** the single request baseline at 100% can show an error rate of 100%, as the small error case does.
- **Repeatable:** the random numbers are seeded by strategy and release, so a run gives the same figures again.
- **API:** `GET /api/estate`, `POST /api/drift` and `POST /api/rollout`. An unknown id, strategy or release gets an error status. `GET /health` answers a platform check.
- **Privacy:** no database, no accounts and no model calls.
- **Tests:** pytest covers drift findings, canary rollbacks, a blue-green rollback, the warning, repeatability and the API.
- **Not included:** no Terraform is run, no cluster is contacted, and the definitions shown are text only.
