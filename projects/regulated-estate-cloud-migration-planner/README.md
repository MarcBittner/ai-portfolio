# Data Center to Cloud Migration Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://regulated-estate-cloud-migration-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company moving servers out of its own data center has to decide where each one goes, in
what order, and how to get back if a move fails. This planner reads a server list, picks a
cloud service for the hosts it can place, groups the move into waves and writes the first infrastructure files.

**Live demo: [regulated-estate-cloud-migration-planner.demo.tanglement.ai](https://regulated-estate-cloud-migration-planner.demo.tanglement.ai)**

All servers and data are invented.

![The planned target for each server](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-estate-cloud-migration-planner/docs/main.webp)

## Try it

1. Leave the card payments data center selected and press **Plan**. The table gives each host a target and says who decided. It can take a while when the model is asked.
2. Look for hosts marked manual-review. The planner leaves those to a person.
3. Read the runbook. The ledger database is in wave 1, and the edge load balancer moves in the last wave.
4. Press **Write the customer summary**. A tag beside the text says where it came from.
5. Press **Load the hand-built sample**, then **Lint**. It lists problems such as a public database and a hard-coded password.

## What it does

| Part | What it does |
|---|---|
| Plan | Three sample estates and one with a dependency cycle, which is rejected |
| Targets | A cloud service per host, or manual review |
| Artifacts | Terraform, CloudFormation, a Jenkinsfile and Consul health checks |
| Runbook | Waves in dependency order and data copy hours |
| Customer summary | A short brief of the sample now selected, planned without the model |
| Lint | Checks pasted Terraform against eight rules |
| Eval | Scores placements against a labelled host list, and the lint rules |

## How the AI is kept honest

- **Rules decide first.** The model is asked to place a host only when the fixed rules cannot. The limit: it also writes the summary when you ask for one.
- **A keyword beats the model.** If the owner's notes name a clear kind of work and the model says something else, the notes win. The limit: the keyword list is short and can misread a note.
- **A bare guess goes to a person.** With no keyword in the notes, a model answer of a plain virtual machine or container is not accepted. The limit: a more specific service named by the model is still accepted.
- **The samples' Terraform passes the lint.** The page runs the same checks on what it generates and shows the count. The limit: the checks are pattern matches, not a parser, and nothing is applied.

![The hand-built sample with its lint findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-estate-cloud-migration-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Placement rules]
  R -->|cannot place| M[Model gateway]
  M --> K[Keyword and allowed-target checks]
  R --> W[Waves, runbook, artifacts]
  K --> W
  W --> L[Lint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/regulated-estate-cloud-migration-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m estate.evaluate
uvicorn estate.api:app --port 8040   # http://127.0.0.1:8040
```

Without `LLM_GATEWAY_URL` set, a template writes the summary.

## Technical details

- **Waves:** hosts move after everything they depend on. A cycle is reported as an error.
- **Copy time:** data size at an assumed 500 megabits a second.
- **Summary check:** a reply with digits that are not in the plan's facts, or one that is too long, is replaced by a template. Wrong sentences with right digits pass.
- **Not included:** discovery of real servers, applying any file, sign-in and storage of your input.
