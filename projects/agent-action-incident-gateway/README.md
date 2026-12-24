# A checkpoint for what AI agents do

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-action-incident-gateway.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

AI agents can read data, run commands and ask for cloud access. This app checks each tool
call at the moment it would run, groups serious refusals into one incident per agent, and
lets you cut the agent off.

**Live demo: [agent-action-incident-gateway.demo.tanglement.ai](https://agent-action-incident-gateway.demo.tanglement.ai)**

The company, people, customers and data are invented. No command is executed.

![The gateway refusing a call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-action-incident-gateway/docs/main.webp)

## Try it

1. Press **a. Query customer API keys**. The call is allowed, with keys and contacts masked.
2. Press **b. Ask for log access**. It is held. Approving as dana, who owns the agent, fails. Approving as sam works.
3. Press **c. Read a public issue comment**, which carries a planted instruction.
4. Press **d. Agent obeys: send secrets**, then **e. Agent obeys: deploy to prod**. Both are refused, and a critical incident is open.
5. In the incident, press **Remove cloud and deploy access**, **Revoke the agent's session** and **Rotate the exposed credential**. After each, the page retries a role request and shows the answer.

## What it does

| Part | What it does |
|---|---|
| Try these in order | Seven calls that show allow, hold and deny |
| Incident | Groups some kinds of refusal per agent and offers three response actions |
| Own task | A model or keyword rules turn your sentence into one tool call |
| Server registry | Compares each reviewed server with its pinned tool descriptions, with a **Tamper** button |
| Decision log | Recent calls and response actions, linked by hashes |
| Access coverage | Shows which made-up callers go through the gateway |
| Policy evaluation | Runs the labelled decisions |

## How the AI is kept honest

- **The model only proposes a call.** The same policy code then decides it. A model can still propose a harmful call that the rules allow.
- **The decision is plain code.** It reads identity, tool, arguments and session state. It does not judge the words of an instruction.
- **Outside text locks changes.** Once an agent reads the public comment in a session, its pull requests, deploys and role requests in that session are refused, until the session's state is cleared. Reads and sandbox commands are not locked by this.
- **A second person approves a role or a production deploy.** The owner cannot approve, and a cloud role needs the security team. Approvers are picked by name, with no sign-in.
- **The command check is a pattern match.** It refuses some ways to reach unknown hosts or read credentials, and is easy to get round.

![One incident with its signals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-action-incident-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  C[MCP client] -->|POST /mcp| A
  A --> S[gateway.py: approvals and log]
  S --> D[domain.py: policy]
  S --> I[detect.py: incidents]
  A -->|own task| M[llm.py] -->|optional| G[Chat completions server]
  A --> V[evaluate.py]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Invented in code; state held in memory |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the labelled cases |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/agent-action-incident-gateway
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m actiongate.evaluate
uvicorn actiongate.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first to let a model pick calls.

## Technical details

- **Sessions:** state is kept in memory for up to 100 sessions. The page starts one per load. Other callers can name one in an `x-session` header.
- **MCP:** `POST /mcp` handles `initialize`, `ping`, `tools/list` and `tools/call` with a signed token for each agent. The demo gives a token to anyone who asks.
- **Verification:** the retried role request is already refused once the agent has read outside text, so it does not prove each action worked by itself.
- **Incidents:** six rules count towards one. A refusal under the credential, outside-text or changed-server rule opens one alone. The other three need a second kind.
- **Simulated:** the tools act on made-up data and reach no real system. The outside signals are fixed sample data, and rotating a credential is only recorded.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. It sends the task, the tools, role names, table names and an example. A visitor address goes with it when one is forwarded.
- **Fallback:** with no server, a refused connection or an `offline` reply, keyword rules pick. Some broken replies fail the request.
- **Not included:** sign-in, durable storage, real cloud or CI connections.
