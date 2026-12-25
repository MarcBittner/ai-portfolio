# Release checks, drift and safe rollouts

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that ship health software have to prove each release was checked, spot hand edits to
their servers, and undo a bad version fast. This one-page app shows those three steps of a
release path as a simulation.

All data is invented. The app runs no scanner, does not run Terraform and touches no cloud
account.

![A blocked merge with each finding, its rule and its fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-pipeline-compliance-gate/docs/main.webp)

## Try it

1. Start it as in Run it. Press **Run pipeline gate** with every box ticked. The merge is blocked, and each finding shows its rule, its controls, an evidence line and a fix.
2. Untick the boxes and run again: the release is allowed. Tick only the missing owner tag: a warning, not a block.
3. Press **Run drift check**. Four hand edits are listed, each with a plan line and a suggested action.
4. Choose **Canary** and **Error spike appears at 25% traffic**, then press **Run release**. The new version passes at 5%, fails at 25%, and traffic goes back to the old one.
5. Choose **Blue-green** with the same release and run it. The fault now reaches all of the traffic instead of a quarter of it.

## What it does

The app is one page with three parts.

| Part | What it does |
|---|---|
| Compliance checks in the pipeline | Turns the changes you tick into stage results mapped to HIPAA, SOC 2 and ISO 27001 controls |
| Drift against Terraform state | Compares a stored state with a changed copy and suggests apply, import or a code change |
| Deploy with blue-green or canary | Plays a release step by step over made-up traffic and rolls it back when a step with enough traffic fails |

## Why it is built this way

- **A serious finding blocks the merge.** High and medium findings block, low findings only warn. A waiver by finding id is possible through the API, not on the page. The findings come from a fixed list, not from scanning code.
- **Each finding names its controls.** The result groups them by framework. The mapping is written by hand and is not an audit opinion.
- **Drift is a comparison with reviewed state.** The app compares two sets of values held in memory, and each difference gets a suggested action. It does not read a real state file.
- **The new version is judged against the old one.** With at least 400 requests, a step fails when its error rate is more than 1.0 point higher, or its slow-end latency is over 1.25 times the old one.
- **Too little traffic does not roll back.** Under 400 requests the canary moves to the next step. A small fault can then be promoted, and the page adds a warning in the scripted case of that.

![A canary release that failed at a quarter of the traffic and rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-pipeline-compliance-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[Gate rules]
  A --> D[Drift compare]
  A --> R[Rollout simulation]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Page | One static HTML page with an inline script |
| Data | Fixed lists in the code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this from the project folder.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn pipegate.api:app --port 8040   # http://localhost:8040
```

Run the tests with .venv/bin/pytest -q.

## Technical details

- **No model:** the app makes no AI calls.
- **Privacy:** there is no sign-in and nothing is saved.
- **Rollout steps:** canary moves through 5, 25, 50 and 100 percent. Blue-green starts with smoke checks and then moves all traffic at once.
- **Numbers:** the traffic is made up, with a fixed seed where it is random, so the same choice gives the same result.
- **Examples shown:** the page prints a pipeline definition, and a canary or load balancer definition. The app does not run them.
- **API:** GET /api/estate, POST /api/gate, POST /api/drift and POST /api/rollout.
- **Not included:** real scanners, a real cloud account, and saved audit records.
