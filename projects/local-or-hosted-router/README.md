# Local or Hosted Router

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://local-or-hosted-router-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-HTTP%20and%20stdio-555)](https://modelcontextprotocol.io/)
![qwen2.5 3b](https://img.shields.io/badge/local-qwen2.5%3A3b-555)
![Claude Haiku](https://img.shields.io/badge/hosted-Claude_Haiku-D97757)

A platform team wants engineers' requests to run on a small local model when it is good enough, and on a hosted model when it is not.
This app decides which, shows the measured results behind the decision, and offers it to coding agents and to other teams' build pipelines.
The example teams build healthcare supply chain software.

**Live demo: [local-or-hosted-router-demo.tanglement.dev](https://local-or-hosted-router-demo.tanglement.dev)**

All teams, tickets and orders are invented. The model answers in the eval are real, recorded runs.

![A Java question routed to the hosted model, with both recorded answers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/local-or-hosted-router/docs/route.webp)

## Try it

1. On **Route a request**, keep the sample `java-read-2` and press **Route it**. It goes to hosted with score 70, and the two reasons are listed.
2. Press **Show recorded answers**. The local model says 12 and fails. The hosted model says 7 and passes.
3. Open **Measured eval** and drag the slider from 20 to 25. Hosted requests drop from 18 to 12 of 24, and passes drop from 23 to 21.
4. Open **MCP server** and press **Call tool**. The result names the team behind the token. Choose **a wrong token** and call again: it is refused.
5. Open **Team rollout**. **Your calls** counts your call, and each team that has not adopted the check has a reason.

## Screens

| Screen | What it does |
|---|---|
| Route a request | Score, reasons and decision for one request, its recorded answers, and a live run |
| Measured eval | Pass rate and hosted share at a chosen threshold, by kind of request, with the failures |
| MCP server | The three tools, a call with a chosen token, and client setup for HTTP and stdio |
| Team rollout | Which teams run the check, their weekly calls, and why the others do not |

## How the AI is kept honest

- **The score is built on one half and judged on the other.** How often the local model failed a kind of request comes from 24 dev requests. The headline figures come from the other 24. With three test requests per kind, one answer moves a kind by a third.
- **Answers are graded by code.** Checkers compare numbers and JSON, run SQL against a small SQLite table, and test regular expressions on strings. A right answer in the wrong format fails.
- **The recorded answers are real.** `scripts/measure.py` ran the 48 requests once on each model. The files in `data/` hold what came back, and another run can differ.
- **The router states its cost.** At the default threshold it keeps only 6 of 24 test requests local. Raising the threshold keeps more and passes fewer.
- **A live run says who answered.** **Run it on the shared gateway** prints the label of the model tier that replied, which may not be the model the router chose.

![The eval by kind of request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/local-or-hosted-router/docs/eval.webp)

## Architecture

```mermaid
flowchart LR
  A[Coding agent] -->|MCP over HTTP or stdio| T[Three tools]
  B[Browser] --> F[FastAPI app] --> T
  G[Composite action in a team's repository] --> Q[Gate]
  T --> R[Router]
  Q --> R
  R --> D[(Tasks and recorded answers)]
  F -->|live run| L[Shared model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one HTML page |
| Agent interface | MCP Python SDK, streamable HTTP and stdio, bearer token per team |
| Pipeline | GitHub composite action that runs `python -m routedesk.gate` |
| Models measured | qwen2.5:3b on Ollama, Claude Haiku |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/local-or-hosted-router
pip install -e '.[dev]'
pytest
python -m routedesk.gate
uvicorn routedesk.api:app --app-dir src --port 8080
```

For stdio: `ROUTER_TOKEN=demo-platform python -m routedesk.server`.

## Technical details

- **Score:** 60 times the dev failure rate of the kind, plus 3 per condition word (at most 9), 6 for four or more numbers, 10 for a code block and 5 for a long request. A kind without measurements counts as a 50% failure rate. The default threshold is 20.
- **Gate:** the action fails a build when fewer than 90% of test requests pass or more than 80% go to hosted. It grades the recorded answers, so it catches changes to the router, not to a model. A team copies `docs/example-workflow.yml`.
- **Tokens:** the demo tokens are public and there for trying the access rules. A real deployment issues secret ones. A team token sees its own adoption row; the platform token sees all.
- **Privacy:** call counts are held in memory per visitor cookie and are gone at restart. A live run sends the request text to the shared gateway.
- **Limits:** 48 short requests in eight kinds. The declared kind is trusted. Team names, call history and notes are invented.
