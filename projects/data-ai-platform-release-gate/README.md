# Data and AI platform release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-ai-platform-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A test team wants sensor readings in a data lakehouse and an assistant that answers from
its procedures. This demo shows the yes or no: security findings, a crash drill on the
data stream, assistant tests, then promotion from dev to staging to prod.

**Live demo: [data-ai-platform-release-gate.demo.tanglement.ai](https://data-ai-platform-release-gate.demo.tanglement.ai)**

All data is invented.

![The request form beside seven open security findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-ai-platform-release-gate/docs/main.webp)

## Try it

1. Press **Run replay drill**. It says FAIL, with 1137 duplicate readings and a 26.4 s recovery against a 26 s target. The sample rows show operator names in clear.
2. Press **Run assistant tests**. 3 of 5 pass. In both failures the assistant returns a record meant for HR only.
3. Press **Promote to next environment**. It is blocked by the two failing runs and four high findings.
4. Press **Use platform template**, then **Run replay drill**, **Run assistant tests**, and **Promote to next environment** twice. The request reaches staging, then prod.
5. Untick **Private VPC endpoint**, run both again and press **Promote to next environment** twice. Staging accepts the medium finding. Prod does not, and names SEC-03.

## What it does

| Part of the page | What it shows |
|---|---|
| Data product request | The settings, the promote button and the reasons for a block |
| Security findings | Seven controls, each open one with a severity, a fix-by date and a fix button |
| Stream replay drill | Missing and duplicate readings, recovery time and what an analyst would see |
| Assistant regression tests | Five questions with the expected and actual source |
| Generated from the request | A Terraform file, a Databricks bundle and Unity Catalog SQL |

## Why it is built this way

- **A pass counts for the settings it was run on.** Each result carries a hash of the request, and promotion asks for a matching one. The limit: the hash shows which version was claimed as run, and a caller can get it without running anything.
- **Results come from the server.** The browser sends settings and hashes, not results, and on a move to staging or prod a matching hash makes the server run that check again. The limit: the browser also sends the current environment, so a hand-written call can skip staging.
- **Severity decides where a finding stops a request.** A high finding blocks staging, and an open finding of either severity blocks prod. The limit: fix-by dates are counted from today at each review (high 5 days, medium 15), so none becomes overdue.
- **The assistant tests use fixed code, not a model.** The same request gets the same result. The limit: this is a stand-in for Bedrock, and its guardrail is a short pattern on the question that is sensitive to capitals.

![The reasons listed when the draft request is blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-ai-platform-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Security controls]
  A --> D[Replay drill on SQLite]
  A --> T[Assistant tests]
  A --> R[File renderer]
  C & D & T --> G[Promotion gate]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Database | SQLite in memory, for the drill |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn release_gate.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Drill:** 12,000 readings, a crash at reading 9,137 and a restart from the last checkpoint. Recovery time comes from a formula with a 20 s restart, 200 readings a second arriving and 1,000 a second processed.
- **Pass mark:** no missing or duplicate readings, and recovery within 26 s.
- **Generated files:** they are shown on the page, not applied. Product and team names start with a letter and are 3 to 31 lowercase letters, digits or dashes.
- **API:** `GET /api/presets`, `POST /api/review`, `POST /api/replay`, `POST /api/assistant`, `POST /api/promote`, `GET /health`.
- **Tests:** the findings and their fixes, the generated files, the drill, the assistant cases, some of the promotion rules and one rejected team name.
- **Not included:** any AWS or Databricks connection, a language model, sign-in, and saved state.
