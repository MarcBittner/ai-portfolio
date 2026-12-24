# Safe tools for agents that design machine parts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cad-agent-mcp-service.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

If an AI agent is allowed to design parts, someone needs to limit what it can call, contain
the code it runs and keep a record. This app does that for simple plates and discs, with an
agent that turns a short request into a part.

**Live demo: [cad-agent-mcp-service.demo.tanglement.ai](https://cad-agent-mcp-service.demo.tanglement.ai)**

All data is invented.

![A blocked attack and its run record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cad-agent-mcp-service/docs/main.webp)

## Try it

1. On the **1 Job** tab, press **Submit job**. The preloaded script makes a plate with two holes, and the run record shows what ran.
2. Press **Attack: open a network connection**, then **Submit job**. The job is denied, and the record names the check that stopped it.
3. On the **2 Red team** tab, press **Run red-team suite**. It tries 15 attacks and reports how many were blocked.
4. On the **3 Design agent** tab, press **Plate that needs a repair (wall too thin)**, then **Design it**. The holes are moved inward and a price quote appears.
5. Press **Impossible mass budget**, then **Design it**. The answer is infeasible, with the reason.

## Screens

| Screen | What it does |
|---|---|
| 1 Job | Submits a script as a chosen identity and shows the run record |
| 2 Red team | Runs the attack suite against the live controls |
| 3 Design agent | Builds a part from a written request through the tools |
| 4 Onboarding | Registers a new agent and tries its first scored run |
| 5 Eval | Scores design requests in four classes |
| 6 Audit | Shows the chain of records and whether it verifies |

## How the AI is kept honest

- **The agent works through tools.** The design agent calls the same MCP handler as an outside agent, so it is scope-checked and recorded the same way. The limit: it calls that handler inside the service, not over the network.
- **Scripts run in a separate process.** It gets an empty set of secrets, limits on processor and clock time, a syntax check and a Python audit hook. The limit: this is not a virtual machine, and native code could get past the hook.
- **Each record carries the hash of the one before.** The database rejects plain updates and deletes. The limit: unless `AUDIT_DB` names a file, a restart empties the log.

![A part built by the design agent with its tool calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cad-agent-mcp-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  X[Outside agent] -->|MCP| A
  A --> T[Scoped tools and part model]
  A --> Q[Job queue] --> S[Sandbox process]
  A --> D[Design agent] --> T
  D -->|optional| G[Model gateway]
  A --> L[(Audit log in SQLite)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| Agent interface | MCP over JSON-RPC at one address |
| Audit | SQLite, in memory by default |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus design and attack suites |

## Run it

Needs Python 3.11 or newer on Linux.

```bash
cd projects/cad-agent-mcp-service
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn cad_agent.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key. With **Shared LLM gateway** picked on the design tab, a model may phrase the summary or read the request.

## Technical details

- **Tools:** `create_part`, `add_hole`, `get_properties`, `check_dfm`, `quote`, `render_svg`, `list_parts` and `run_cad_script`.
- **Permissions:** each tool needs one of four scopes. The demo tokens are public, and the onboarding flow hands out new ones to any visitor. They show the check and protect nothing.
- **Queue:** 2 workers, and a cap of 4 pending jobs for each identity. A flood of jobs from others can get past the cap.
- **Model:** it also reads a request the rules cannot parse. Sizes, hole diameter and mass budget it returns are checked against the digits in the request. Shape, material, hole count and layout are not.
- **Privacy:** there is no login. Recent job records and audit records are visible to any visitor. A gateway request sends the request text or the part facts, with a short hash of the connection address.
- **Eval:** 8 written requests in four classes, and the gate fails if one misses. They test this code, not real design work.
- **Not included:** a real CAD engine or files for a machine. Masses, checks and quotes come from a small teaching model.
