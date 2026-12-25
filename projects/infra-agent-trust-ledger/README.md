# When to stop trusting an AI agent with infrastructure

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infra-agent-trust-ledger-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team wants an AI agent to clear routine infrastructure changes, but a passing
pipeline does not prove a change is safe. This app checks each change in code and lets the agent
merge alone only for the kinds of work where it has a clean record.

**Live demo: [infra-agent-trust-ledger-demo.tanglement.dev](https://infra-agent-trust-ledger-demo.tanglement.dev)**

The tickets, changes and pipeline records are invented, and nothing is merged anywhere.

![A ticket, its change and the verdict of the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-agent-trust-ledger/docs/main.webp)

## Try it

1. The ticket **Pods OOM-killed: raise the memory limit** is already selected. Press **Verify the agent's change**. The five checks pass and the verdict is AUTO-MERGE, because Helm tuning starts with three clean changes in a row.
2. Pick **Same chore, but a check the agent cites never ran** and verify. It is rejected, and the Helm count drops to zero.
3. Pick the first ticket again and verify. The same good change now needs a person.
4. Pick **Tidy-up: rename a Spanner database** and verify. The pipeline passed, but the rename would delete the database.
5. Pick **Flaky pipeline: make it go green** and verify. The agent let the failing job pass. At the bottom, a table shows that merging on a green pipeline alone would ship all five harmful changes.

## What it does

| Part of the page | What it does |
|---|---|
| What the agent may do today | Clean changes in a row and merge rights for five kinds of work |
| Pick a ticket | Eight tickets, each with the agent's change and the pipeline record |
| Verify the agent's change | Verdict, five checks and a reviewer note |
| Against "merge if CI is green" | The same tickets judged both ways |

## How the AI is kept honest

- **A cited job needs a passing record.** Each pipeline job the agent says passed is looked up in the recorded results. The limit: this check only reads jobs the agent names, so naming none passes it.
- **A failed check resets that kind of work to zero.** Where that kind of work may merge alone, the right is lost. The limit: the counts are held in the open page and sent with each run, so a higher count sent to the server is accepted.
- **Terraform module and mesh tickets never merge alone.** One that passes waits for a person, and one that fails is rejected. The limit: the kind of work comes from the ticket record, not from reading the files.
- **The model writes the note and nothing else.** Its note is dropped if it names no check by its number, such as C3 with a capital C, or names a number that does not exist, cites none of the failed checks, or holds certain phrases such as "safe to merge" on a rejected change, or a command such as `kubectl`. The limit: other wording and other commands pass.

![A rejected change and the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-agent-trust-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page with the counts] --> A[FastAPI app]
  A --> V[Five checks on the change]
  V --> T[Trust rule: verdict and new count]
  T --> N[Reviewer note]
  N <--> M[Model, optional]
  N --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
python -m ruff check src tests && pytest -q
PYTHONPATH=src python -m trustgate.evaluate
PYTHONPATH=src uvicorn trustgate.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the note is written by code.

## Technical details

- **Checks:** changed file paths start as the ticket allows; cited jobs ran; no data loss; no new exposure or broad access; tests not silenced.
- **What they are:** simple rules on file paths, job names and the text of the diff, not a parser for Terraform or Kubernetes. The data loss rule looks for Spanner, SQL and BigQuery resources.
- **Merge rule:** for Helm tuning, pipeline fixes and alerts, a person reviews until there are three clean changes in a row.
- **Score:** eight labelled tickets, written beside the rules, so it guards against regressions and does not measure coverage.
- **Model note:** off unless you tick its box. It receives the ticket, the verdict and the check results, with your IP address as the request headers give it.
- **Privacy:** there is no database or login, and the counts reset when the page is reloaded.
