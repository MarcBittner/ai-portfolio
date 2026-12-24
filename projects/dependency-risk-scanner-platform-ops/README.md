# Incident agent for a package scan platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dependency-risk-scanner-platform-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service that scans software packages gets slow or starts failing, and someone is paged. This
app gathers the numbers, deploys, config changes and logs and tests six possible causes. Where it
proposes a change, a person approves or rejects it.

**Live demo: [dependency-risk-scanner-platform-ops.demo.tanglement.ai](https://dependency-risk-scanner-platform-ops.demo.tanglement.ai)**

The telemetry is generated and invented, and approving a fix only simulates it.

![An incident with its verdict, proposed actions and capacity check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dependency-risk-scanner-platform-ops/docs/main.webp)

## Try it

1. Keep the first alert, "1. Scan p95 SLO burning in us-central1, queue growing", and press **Investigate** below the list. One bulk source has flooded the queue.
2. Under the actions, read **Blast-radius check**. The load needs 119 workers, the database connection budget allows 80, so the source is also throttled.
3. Press **Approve** on `scale_workers`. A simulated effect appears, and the audit trail records the decision.
4. Pick the alert that starts "2." and press **Investigate**: a rollback of a bad deploy. Pick "3." and do the same: no action.
5. Open **Scorecard** to see the offline test.

## What it does

| Part | What it does |
|---|---|
| Alerts | Seven generated incident types, with a choice of variants |
| Evidence | Metrics, deploys, events, config, logs, past incidents and runbooks, each with an id you can open |
| Verdict | A score for each of six causes |
| Actions | Proposed changes with **Approve** and **Reject** buttons |
| Hand-off note | A short note from a model, or from fixed rules |
| Audit trail | Steps and decisions, chained by hash |
| Scorecard | The agent against a rule that goes by the alert name |

## How the AI is kept honest

- **The model does not pick the cause or the fix.** Weighted checks in code score the causes. The model is asked only for the hand-off note, after the actions exist. The limit: the checks were written for the generated incidents in this repo.
- **Region names in a note are partly checked.** A name such as `eu-west1` that is not in the incident gets the note replaced by rules text. Many other names, and numbers, get through.
- **A large worker change is turned down in code.** The limit comes from the database connection budget and the node pool. Cost and other regions are shown but not tested.
- **Infrastructure changes wait for a person.** Paging someone is sent at once. There is no sign-in, so anyone who can call the app can approve.
- **Log lines that look like orders are set aside.** Four patterns are matched. Other wording passes, and kept log text does count in some cause checks.

![An approved action and the audit trail after it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dependency-risk-scanner-platform-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[sim.py: generated incident]
  A --> C[agent.py: checks and verdict]
  C --> T[tools.py: evidence and limits]
  C --> L[audit.py: hash chain]
  A --> N[narrate.py: hand-off note]
  N -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own browser script |
| Search | A small BM25 ranking written here |
| AI | An optional model gateway with a chat completions endpoint |
| Data | Generated in code; the latest runs kept in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/dependency-risk-scanner-platform-ops
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m scanops.evaluate
PYTHONPATH=src uvicorn scanops.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser. Set `LLM_GATEWAY_URL` to have a model write the note.

## Technical details

- **Verdict:** the best cause needs a score of at least 0.60 and a clear lead over the next one. Otherwise the app pages the incident commander and proposes no change.
- **Sizing:** workers needed is the arrival rate with a fifth added, divided by 0.8 jobs a second per worker. The cap is 80.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name. Some replies in an unexpected shape leave the note stuck on "Writing…".
- **Privacy:** with a model set, the alert, cause and proposed tool names go to the gateway, with a visitor address.
- **Test set:** 21 generated cases. It checks for regressions and says nothing about accuracy on real incidents.
- **Limits:** nothing is connected to real infrastructure. Visitors share the memory of the latest 40 runs, and a restart clears it. Someone who can rewrite that memory could rebuild the hash chain.
