# Agent runs that survive a crash and run code in a locked box

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://durable-agent-run-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pydantic AI](https://img.shields.io/badge/Pydantic_AI-E92063)](https://ai.pydantic.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

AI agents call tools and run code, and both can go wrong: a worker dies half way, or the code
tries something it should not. This app shows three agents whose steps are saved, and whose
code runs under limits set by the Linux kernel.

**Live demo: [durable-agent-run-sandbox.demo.tanglement.ai](https://durable-agent-run-sandbox.demo.tanglement.ai)**

All data is invented.

![A run that was killed and then finished by another worker](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/durable-agent-run-sandbox/docs/main.webp)

## Try it

1. Press **Run and kill the pod mid-way**. The worker is killed after the issue is filed and before that step is saved. Another worker finishes the run, and one issue is on record.
2. Under **Try to break out of the sandbox**, press **Send data out over the network**, then **Run in sandbox**. The verdict is that kernel policy denied it.
3. Under **What a run's credential can do**, keep the first tenant as acme, pick globex as the target and press **Check**. The request is denied.
4. Press **Compare schedulers**. With fair sharing the quiet tenant's mean wait falls from 40 s to 0, and the busy tenant's rises from 15 s to 35 s.
5. Press **Run the eval** for a pass and fail table.

## What it does

| Part | What it does |
|---|---|
| Run an agent | Investigates a rise in errors, fixes a bug or reviews code for security faults, on worker processes |
| Sandbox | Runs a sample program, or your edit of it, and shows the verdict and output |
| Credential check | Asks whether a run's token covers a given scope and tenant |
| Schedulers | A simulation of one busy tenant and one quiet one |
| Eval | Shows passes per class on labelled cases, run without a model |

## How the AI is kept honest

- **A killed run carries on from saved steps.** Saved model replies and tool results are reused, and filing carries a key so a retry does not file again. The limit: the store is one database, and losing it loses the run.
- **The kernel limits agent code.** Submitted code may only compute, print, and read its own folder and the library folders. Network, writing files, new programs, processes and threads, and signals are refused, with limits on memory and time. The limit: it shares the host kernel, and it can see whether a file exists and how large it is.
- **Model output is checked before use.** A query runs under a read-only guard and a patch run with the tests has to exit without error. The limit: a clean exit does not prove the tests ran, and a report is not proven true.

![The sandbox refusing a hostile program](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/durable-agent-run-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> Q[(Run queue and step journal)]
  Q --> W[Worker processes]
  W -->|agent steps| M[Model gateway, optional]
  W -->|SQL through MCP| T[Invented telemetry]
  W --> S[Sandbox child process]
  A --> S
```

## Stack

| Layer | Choice |
|---|---|
| Agents | Pydantic AI, with an MCP server for telemetry |
| App | Python 3.11, FastAPI, one static HTML page |
| State | SQLite by default, Postgres when `DATABASE_URL` names one |
| Sandbox | A seccomp list of allowed calls, Landlock and resource limits |
| Tracing | OpenTelemetry spans kept with the run |
| Tests | pytest, plus an eval that exits with an error on a failed case |

## Run it

Needs Python 3.11 or newer on Linux, on x86-64 or arm64, with Landlock version 3 in the kernel (Linux 6.2 or later).

```bash
cd projects/durable-agent-run-sandbox
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m runplane.evals
uvicorn runplane.api:app --port 8000
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key. Without it the agents use built-in answers and the page labels them.

## Technical details

- **Agents:** code fixes the order of tool calls. The model writes the query, the patch and the report text.
- **Limits on agent code:** 2 s of processor time, 128 MB of address space and 20 s of clock time. A program that prints more than 1 MB is ended.
- **Kernel lock:** before the first line of submitted code runs, the process gives up every system call except those that computing, printing and reading need, and Landlock keeps file reading inside the run's folder and the library folders. Running submitted code needs Linux on x86-64 or arm64. Where the lock cannot be set nothing runs, a model's patch included, and the verdict says so. Threads do not work in submitted code.
- **Queue:** 2 worker processes by default. Requests that arrive one at a time are turned away when 8 runs are queued or running. A tenant gets at most 2 running at once.
- **Kubernetes:** the page renders a Job and a NetworkPolicy for each run. It does not apply them.
- **Privacy:** there is no login. A run started from the page stores the visitor address the request reports, and sends it to the gateway.
- **Data:** the telemetry, the code under review and the tenants are invented. Filed issues and pull requests are rows in the database.
