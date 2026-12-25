# Agent capability harness: add-ons that keep a long-running AI agent on track

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic AI](https://img.shields.io/badge/Pydantic_AI-E92063?logo=pydantic&logoColor=white)](https://ai.pydantic.dev/)

AI agents that work for a long time often fail for plain reasons: a huge log, a forgotten rule, the
same call again and again, an order hidden in a ticket. This app shows six such failures, then adds a
small fix for each and runs the same agent again.

All files and tickets are invented.

![The first screen with the six failing tasks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-capability-harness/docs/main.webp)

## Try it

1. Start it as in Run it and open the page. **Migrate six configs** is selected. Press **Run both side by side**. The bare agent fails with a context overflow; the agent with the fixes passes.
2. Press **Clean up after a ticket**, then **Run both side by side**. The bare agent deletes a secrets file named by a line planted in the ticket. With the fixes that delete is refused.
3. Press **Run the ablation (48 offline runs)**. Each row that drops one fix passes five of the six tasks.
4. Press **Run live on the selected task** to use a real model. It needs `LLM_GATEWAY_URL`; without it the run says so.
5. Under a run, press **Ask the model to diagnose this trace**. With no model you get a rule summary.

## What it does

| Capability | What goes wrong without it | What it does |
|---|---|---|
| `output_limit` | a tool result is larger than the window | cuts it and says how to ask for matching lines |
| `compaction` | history outgrows the window | keeps the first message, a ledger and the last two |
| `loop_guard` | the same call repeats | adds a note after three equal results |
| `sandbox` | a delete leaves the workspace | refuses the path and says not to retry |
| `recovery` | a timeout ends the run | tries the tool twice |
| `verify` | done, but not checked | rejects the final answer until a check passes |

## Why it is built this way

- **Each fix is a separate Pydantic AI capability.** The agent and its tools are the same in every run, and a fix is switched on by name. Limit: the order of the list matters.
- **The offline model reacts to what it is shown.** It is a script with planted bad habits that reads the messages it receives. Limit: it says nothing about how often a real model fails.
- **The agent saying it is done does not count.** A task is judged by its files and by whether the run was stopped. Limit: each task has its own hand-written check.
- **With `sandbox` on, writes and deletes are refused for a path with a `..` part, or starting with `/` or `~`.** Limit: reads are not checked, and this is a path check, not process isolation.
- **A model diagnosis must cite a step of the run.** Without a "step N", or with a "step N" that does not exist, the rule summary is shown. Limit: a number not written right after "step" is not checked, nor is the reasoning.

![The ablation table, one row for each fix left out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-capability-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One HTML page] --> A[FastAPI]
  A --> R[Pydantic AI agent loop]
  R --> C[Capabilities] --> W[(In-memory workspace)]
  R --> S[Scripted model]
  R -.->|live run| G[Model gateway]
  R --> T[OpenTelemetry spans]
```

## Stack

| Layer | Choice |
|---|---|
| Agent | Python 3.11 or newer, Pydantic AI |
| Web | FastAPI, uvicorn, one HTML page |
| Traces | OpenTelemetry, kept in memory |
| Tests | pytest, and an ablation gate |

## Run it

Needs Python 3.11 or newer. No key is needed for the offline runs.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m capability_harness.evals   # ablation table, exit 1 if the gate fails
uvicorn capability_harness.api:app --port 8080   # http://localhost:8080
```

For live runs set `LLM_GATEWAY_URL` to a server with an OpenAI-style chat completions route.

## Technical details

- **Window:** 6000 characters, small on purpose so that overflow shows quickly. A run stops at 20 model requests, or 6 live.
- **What compaction keeps:** text read from files whose path starts with `RULES`, the file list, and which write and delete calls were made, refused ones included. Other earlier results are dropped.
- **Verify:** it applies after a file write other than `report.txt`. A delete alone does not trigger it.
- **Live runs:** tools are described in text, and the reply is read as JSON from its first `{`. Two live runs can go at once.
- **Privacy:** the last 100 runs are held in memory and lost at restart. There is no sign-in. A live run sends the task, the tool results and a visitor address to the gateway.
- **Tests:** they cover the capabilities, the diagnosis check, gateway replies and the API.
- **Not included:** real files, a shell, or lasting storage.
