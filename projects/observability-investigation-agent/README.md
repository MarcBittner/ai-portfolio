# Observability investigation agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://observability-investigation-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An error alert fires for an online shop, and someone on call has to find out why. This app
searches the request records for what the failing requests share, shows its working as
numbered cells, and proposes a fix for a person to approve.

**Live demo: [observability-investigation-agent.demo.tanglement.ai](https://observability-investigation-agent.demo.tanglement.ai)**

The services, customers and request records are invented.

![An investigation of checkout errors with its conclusion and proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/observability-investigation-agent/docs/main.webp)

## Try it

1. The incident about checkout errors is already selected. Press **Investigate** and watch numbered cells appear, from c1.
2. Read the conclusion: one build of checkout explains 96% of the bad requests. Press an evidence id to jump to its cell.
3. In a query cell, change the query and press **Rerun edited query**. The table changes and the conclusion stays.
4. Press **Approve** on the proposed rollback. The status reads executed (simulated) and an audit entry is shown.
5. Pick **Gateway error alert keeps firing**: one customer is the cause. Then pick **p95 alert on inventory**: the alert is not confirmed and no action is proposed.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Six incidents, the query notebook, the hypothesis board, the conclusion and a question box |
| Eval | Scores the agent on 48 generated incidents with a stored answer |
| Skills and MCP | Lists the runbook files and the three tools offered over MCP |

## How the AI is kept honest

- **Code picks the cause.** It compares bad requests with normal ones and tests a candidate against thresholds. The action comes from the runbook that matches the finding. The model writes the summary and turns questions into queries. It does not choose the cause.
- **A summary is checked before it is shown.** It is rejected if it has no citation like [c1] or cites a missing cell that way. Its numbers are compared with the evidence too, but some digit forms get through, and so can a wrong cause in words.
- **A model query is checked against a column list.** A reply that fails that check is replaced by a keyword translator, and the page says which one wrote the query. Some malformed replies cause an error instead, and a valid query can answer a different question.
- **The fix waits for a click.** Approval only records a decision and marks it simulated. There is no sign-in, so it does not show who approved.

![The notebook cells that compare bad requests with normal traffic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/observability-investigation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  G[Generated events] --> Q[Query engine]
  R[Runbook files] --> I[Investigation loop]
  A --> I --> Q
  I -->|facts| N[Model gateway, optional]
  N --> C[Summary check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Data | Events generated in memory, no database |
| Knowledge | Markdown runbooks with thresholds, searched with BM25 |
| Page | One static HTML file with inline scripts |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/observability-investigation-agent
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8031.

## Technical details

- **Events.** Each request record has 13 fields. A scenario is 40 minutes of baseline and 20 of incident. Five have a fault in one value of one field. The sixth is a false alarm, a short slowdown with no faulty field.
- **Agents.** Deploy, infrastructure and traffic are three groups of fields, tried in order of their best candidate. Once one group explains the failures, the others can be closed or skipped.
- **Runbooks.** Most thresholds come from the files in [skills](src/obs_agent/skills). A few are fixed in [agent.py](src/obs_agent/agent.py). The runbook is found by the field name, or by a fixed phrase for the false alarm, so the retrieval score tests that mapping.
- **Eval.** 6 scenarios at 8 seeds each. It measures the agent against generated data, not real traffic.
- **State.** Investigations and the audit log are held in memory and lost on restart.
- **Privacy.** When a gateway is set, questions and the visitor's address are sent to it.
- **Not included.** Real telemetry sources, running any action, sign-in.
