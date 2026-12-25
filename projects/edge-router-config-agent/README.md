# Edge Router Config Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edge-router-config-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An alert wakes an on-call engineer about a network that spans several cities. This app searches
the request records for the cause, proposes a fix, and replays it against recorded traffic
before anyone approves it.

**Live demo: [edge-router-config-agent.demo.tanglement.ai](https://edge-router-config-agent.demo.tanglement.ai)**

All traffic, customers and incidents are invented.

![An investigation with its conclusion and the proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-router-config-agent/docs/main.webp)

## Try it

1. Open the page and press the yellow **Investigate**. Numbered evidence cells appear, then a conclusion that blames a bad routing rule push.
2. Under **Proposed action**, read **Replayed against the recorded traffic**. Press **Approve**. The status changes to "executed (simulated)".
3. In **Try your own rule**, the fields already hold "pop" and "iad-1". Press **Replay**. It fails, because it covers 17% of the bad requests.
4. Pick **Auth error alert keeps firing** and press **Investigate**: the proposal is a rate limit for one customer. Do the same with **p95 alert on the REST API**: no action is proposed.
5. Open **Route explainer** and press **EU-resident tenant, home origin down**. A table shows the rules it checked, and no origin is chosen.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Six incidents, their evidence, the proposed action and your own rule |
| Route explainer | Traces a routing decision rule by rule |
| Eval | Accuracy scores over seeded incidents |
| Skills and MCP | The runbook files, and the tools served at `POST /mcp` |

## How the AI is kept honest

- **Code picks the cause and the fix.** The investigation compares bad requests with normal ones without a model. A model only writes short explanations and queries. The limit: the code knows five kinds of fault and a false alarm, built against this invented data.
- **A model summary is checked before it is shown.** It is dropped if it has no citation written like `[c1]`, if such a citation names a missing cell, or if a number the check reads is not in the findings. The page then shows text written by code and says why. The limit: meaning is not checked. Other citation forms, numbers written as words, right after letters or starting with a dot, and 2 and 3 get through.
- **A proposal that fails its replay cannot be approved.** The button is disabled and the approval request is refused. The limit: the replay treats matched requests like earlier normal ones, or drops them for a rate limit. Approval only changes a status and adds an audit entry, both in memory.
- **A translated question is checked against fixed lists.** An unknown calculation, time window, column or operator makes the app use a keyword translation and say so. The limit: compared values are not checked, and a single number where a filter expects a list can end in a server error.

![A rule typed by hand, replayed and failing its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-router-config-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[MCP client] -->|POST /mcp| A
  A --> I[agent.py]
  E[events.py generated traffic] --> I
  S[skills markdown files] --> I
  I --> Q[query.py]
  I --> R[replay.py]
  A --> T[router.py]
  A --> N[narrate.py]
  N -.->|optional| G[model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Generated in memory from seeds |
| Model | Optional gateway reached over HTTP |
| Tests | pytest, with a fake local gateway |

## Run it

Needs Python 3.11+.

```bash
cd projects/edge-router-config-agent
./run.sh setup
./run.sh test
./run.sh eval    # prints the score table and rewrites eval-report.md
./run.sh serve   # http://127.0.0.1:8032
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends no key and no model name. Without it, code writes the summaries.

## Technical details

- **Data:** an incident is a 60 minute window of generated requests: 40 minutes of normal traffic, then 20 with the incident. In five cases the fault sits in one value of one field. The false alarm only slows some requests in the last minute.
- **Thresholds:** the alert confirmation ratio and the main minimums for naming a cause are read from the runbook files in the `skills` folder.
- **Privacy:** no sign-in. Investigations and the audit log live in memory, and visitors share the audit log. With a model set, the findings or your question (cut to 200 characters) go to that server, along with a client address (the first `X-Forwarded-For` entry, if sent) in an `x-visitor-id` header. The route explainer sends the customer, location and rule trace.
- **Eval:** the 48 scored incidents all pass. Other seeds do not: some proposals fail their own replay, and a real fault can be read as a false alarm.
- **Tests:** they cover diagnosis, replay, approval, routing and model text.
- **Not included:** a real router, live telemetry, sign-in and rules that match more than one field besides the service.
