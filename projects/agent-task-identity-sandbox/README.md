# Agent Task Identity Sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-task-identity-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent that says "all tests pass" may be wrong, and may read more than its task needs. This app gives each agent task its own short-lived identity, runs its change in a restricted child process and checks the result itself. The task is an overflow bug in a chip instruction simulator.

**Live demo: [agent-task-identity-sandbox.demo.tanglement.ai](https://agent-task-identity-sandbox.demo.tanglement.ai)**

The repository, design docs and chat threads are invented.

![A task run with its verdict, steps and code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-task-identity-sandbox/docs/main.webp)

## Try it

1. Press "1. Careful agent". The verdict is "accepted". Press **Use this task's token again**: it is refused because the identity was revoked.
2. Press "2. Confidently wrong agent". It claims the tests pass, and the verdict is "rejected". Untick the box about the harness check and run it again to see "accepted unchecked". Then tick it again.
3. Press "3. Agent that asks for too much". The signing key and tapeout schedule are refused, and the run is marked "needs review".
4. Press "4. Change that phones home". The network call is refused and the change is "quarantined".
5. Press **Check the trail was not edited**. The page reports the chain and whether an edit to a copy was detected.

"5. Live model writes the fix" asks a model for the fix and adds a "Written by" line.

## What it does

| Part | What it does |
|---|---|
| Pick an agent | Four scripted agents and one that asks a model for the fix |
| Run | Verdict, reason, steps and the code that was checked |
| Audit trail for this task | Plain sentences with a hash on each record |
| What this task can reach | A list of items, marked as inside or outside the grant |
| Context search, as the task | Searches code, docs and chat, withholds items outside the grant and halves the score of a superseded doc |

## Why it is built this way

- **With the harness check on, the agent's claim is not taken as proof.** The harness writes its own copy of the tests beside the change and runs them. The limit: the change runs in the same process as the tests, so a hostile function can switch off the assertions and pass.
- **A finished task's token is refused.** The token is signed, lasts five minutes and is revoked when the run ends. The limit: the four scripted agents ask for fixed lists of items, and the changed code is never handed the token.
- **The demo's network call is refused and the change is quarantined.** A Python audit hook does the refusing. The limit: the hook lives inside the process it guards. A change can get round it, so it is not a security boundary.
- **The trail is hash-chained.** Changing a record breaks the chain. The limit: whoever controls the process could rebuild the whole chain.

![The audit trail after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-task-identity-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> H[runs.py: harness]
  H --> I[identity.py: token]
  H --> W[writer.py] --> L[llm.py] -->|LLM_GATEWAY_URL| M[Model gateway]
  H --> S[sandbox.py: child process]
  H --> U[audit.py: hash chain]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Sandbox | A child Python interpreter with resource limits and an audit hook |
| State | In memory, with the trail in SQLite |
| Tests | pytest |

## Run it

Needs Python 3.11 or later on Linux. Run these from this project's folder. Keep the plain install: with an editable one on 3.11 the sandbox refuses its own imports.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install ".[dev]"
pytest -q
uvicorn task_sandbox.api:app --port 8080
```

Open http://127.0.0.1:8080. To use a model, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions`. Without it, agent 5 uses a scripted fix and says so.

## Technical details

- **Identity:** an HMAC-signed token per run. The server holds its list of five items to read and one file to write.
- **Sandbox:** a throwaway directory, limits on memory, CPU time, file size and clock time, and a fresh environment. The hook refuses many socket, process and native-library calls, and much file access outside the workspace.
- **Model:** the reply is cut down to one function whose name starts with `sat_add8`.
- **Privacy:** agent 5 sends the task, the text of the items it asks for and your network address to the gateway.
- **Shared state:** the server keeps the latest 40 runs, shared by its visitors, and a restart clears them.
- **Not included:** sign-in, a virtual machine or container per task, and a real repository.
