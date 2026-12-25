# A security review agent for a shared platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-tenant-platform-security-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When many customers share one cloud platform, someone has to check that one cannot reach
another's data. This app's agent reviews a simulated platform, reports the weaknesses it
finds, and proposes fixes.

**Live demo: [multi-tenant-platform-security-review.demo.tanglement.ai](https://multi-tenant-platform-security-review.demo.tanglement.ai)**

The platform, its names and its weaknesses are invented. No real system is scanned.

![Verified findings and the agent trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-platform-security-review/docs/main.webp)

## Try it

1. Press **Run the platform review**. The trace shows the plan and the tool calls. Findings appear, and some are rejected with a reason.
2. Click a finding. You see its evidence, severity, a request you can replay and a proposed fix. Press **Explain with the model** for a plain explanation.
3. Read the threat model below. Press **Narrate with the model** for a short summary of it.
4. Press **Try an out-of-scope request**. Another cluster and the excluded key store are refused, and a normal read goes through.
5. Press **Press the kill switch mid-scan**. The run stops.

## What it does

| Part of the page | What it does |
|---|---|
| Agent trace | Plan, tool calls, candidates and verdicts, live |
| Findings | Weaknesses with evidence, severity, replay and fix |
| Scope guard | The allowed cluster, excluded path and request budget |
| Run summary | A short account of the finished run |
| Threat model | Threats built from the service inventory, with matching findings |
| Eval | A score against the planted weaknesses, with and without the verifier, from its own runs |

## How the AI is kept honest

A model is optional and writes summaries and explanations. Code finds, verifies and rates.

- **A verifier step judges candidates.** Many are tested again against a control, and weak-looking decoys are rejected. The limit: some are judged from data already read, and the checks were written for the planted platform.
- **A guard sits outside the model.** It checks host, path, method, request count and the kill switch before the agent's calls. The limit: the path rule compares plain text, an encoded slash gets past it to the excluded key store, and the replay address is not guarded.
- **The threat model comes from rules.** It reads the inventory and attaches matching findings. The limit: it covers what the rules list.

![The guard refusing out-of-scope requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-platform-security-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Planner] --> W[Workers] --> G[Scope guard] --> S[Simulated platform]
  W --> V[Verifier] --> B[Blackboard] --> F[Findings]
  V --> G
  F --> T[Threat model]
  F --> M[Optional model text]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | SQLite held in memory |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8031.

```bash
cd projects/multi-tenant-platform-security-review
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Target:** a control plane simulated inside the program. It opens no socket.
- **Fixes:** proposed text, such as YAML, SQL or Terraform. Nothing applies them.
- **Skipping the verifier:** tick the box on the page to see what decoys look like when reported.
- **Eval:** it scores the agent against the planted list, with no model.
- **State:** recent runs are kept in memory, and there is no sign-in.
- **Not included:** no scanner for real clusters or cloud accounts.
