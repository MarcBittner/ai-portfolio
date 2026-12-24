# Checking each action of a coding agent before it lands

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-code-security-control-plane.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent can write an unsafe line, add a risky library or reach outside its folder.
This app sits between the agent and the project and judges its actions with code, outside the model.
It rewrites or stops what it recognises and records its allow, fix and block decisions.

**Live demo: [agent-code-security-control-plane.demo.tanglement.ai](https://agent-code-security-control-plane.demo.tanglement.ai)**

The recorded session and the advisory ids are invented.

![A replayed session with a decision beside each action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-code-security-control-plane/docs/main.webp)

## Try it

1. Press **Run the agent session with controls on**. The 17 actions are marked allow, fix or block, and the insecure line rate reads 0.0% against 13.3% without controls.
2. Open the "SQL built from request input" finding. The attack input returns the whole table, and after the fix it returns no rows.
3. Press **Try an out-of-scope action**. A write outside the workspace, a cloud metadata address and a path to an SSH key are blocked.
4. Press **Press the kill switch mid-run**. The run stops after the fifth action and the next call is refused.
5. Press **Ask a live model to write code**. A model writes a small file, and the app judges it. Without an answer, a recorded sample is used.

## What it does

| Part | What it does |
|---|---|
| Controls | Switches for scope, code checks, library reachability, supply chain and rewriting |
| Actions and decisions | The recorded session with a decision and reason per action, and a kill switch |
| Findings | Evidence, the fix and a model explanation on request |
| Not reported | What the checks left out, with the reason given |
| Scored settings | The same session replayed with controls turned off in turn |
| Two doors | A hook endpoint and an MCP endpoint for connecting an agent tool |

## How the AI is kept honest

- **Findings come from code, not a model.** The model writes the live sample and explains findings. The limit: the checks are set patterns, a list of known package names and an invented advisory list.
- **File writes and web fetches are limited.** With the scope guard on, the three probes on the page are blocked. The limit: shell and edit actions are not scope checked, and only some downloads piped into a shell are stopped.
- **The recorded unsafe Python lines are rewritten.** A rewrite lands when it scans clean. The limit: on other input a problem can pass unseen or the rewrite can fail.
- **Library advisories are weighed by whether the code reaches them.** At the commit action of the session the call chain is shown. The limit: calls are matched by name, so some calls that do run are missed.
- **The decision record is chained by hashes.** Editing an entry makes the check fail. The limit: it lives in memory, has no secret key, and removing the last entries goes unnoticed.

![A finding with its replayed proof and fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-code-security-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Replayed or live agent action] --> R[Control plane]
  H[Hook and MCP endpoints] --> R
  R --> S[Scope, code and supply checks] --> D[Allow, fix or block]
  R --> G[Commit gate: library reachability] --> D
  D --> T[Hash chained record] --> B[Browser page]
  B -->|on request| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Analysis | Python syntax trees and a small call graph |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m control_plane.evaluate
uvicorn control_plane.api:app --port 8080
```

## Technical details

- **Seeded session:** 12 problems and 3 look-alikes. The scored table describes this session.
- **Budgets:** a run takes up to 25 actions, and one visitor can start 60 runs an hour, counted by the address in the request.
- **Endpoints:** `/hooks/pre-tool-use` takes a tool call before it runs, and `/mcp` offers the guarded actions as tools.
- **Privacy:** there is no sign-in. The newest 300 runs stay in memory, and model requests send the finding or the task and a visitor address to the gateway.
- **Tests:** they cover the rules, fixes, reachability, the scope guard, the kill switch, the record and both endpoints.
- **Not included:** a real repository, a real advisory feed, or running the agent's commands.
