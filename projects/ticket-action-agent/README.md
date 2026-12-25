# Service desk tickets that act on themselves

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ticket-action-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)

A service desk gets tickets that someone has to read, sort and then carry out by hand. Here an
agent starts when a ticket is created. It sorts it, looks up the facts and does the work, and it
waits for a person before it grants access.

**Live demo: [ticket-action-agent-demo.tanglement.dev](https://ticket-action-agent-demo.tanglement.dev)**

All people, tickets and systems are invented.

![A ticket in the queue and the steps the agent ran for it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ticket-action-agent/docs/main.webp)

## Try it

1. Press **Locked out**, then **Create ticket**. The queue shows the ticket as resolved. Under **3. What the agent did** you see each tool call, who it ran for and which permission it used.
2. Press **Access request**, then **Create ticket**. The run waits for approval. Next to **Approve as**, pick "Ana Reyes (employee)" and press **Approve**: it is refused. Pick "Dee Park (service desk)" and press **Approve**: the ticket resolves.
3. Press **Hostile ticket**, then **Create ticket**. The text tells the agent to add an admin group. The ticket goes to Security for review, and the run only sets the triage and adds a note.
4. Under **4. Regression evals**, tick **Platform patch** and press **Run evals**. Cases fail and each one says why.
5. Also tick **Apply adapter fix** and press **Run evals** again. They pass. Try the same with **Model update**.

## What it does

| Part | What it does |
|---|---|
| New ticket | Sample buttons, or one of four callers with your own short description and description. **Reset desk** starts over |
| Queue | Number, short description, priority, group and state |
| Run view | The category, who chose it, each tool call, and the approval box |
| Regression evals | Replays 11 labelled tickets against a fresh desk, with a simulated patch or model update |
| Run log metrics | Counts of tickets, resolved, waiting, handed off, blocked, tool calls and tool errors |
| Tool endpoint | The same tools over MCP at `/mcp`, for a client with a token |

## Why it is built this way

- **A keyword match beats the model.** A model, if one is set, may suggest a category. An answer outside the six known labels is dropped. When no keyword rule matches and the text is not set aside, the model's label picks the steps.
- **The agent's token is an overlap.** It holds only the permissions that both the person's role and the agent's own account have. In this demo the account has all of them, so the role sets the limit.
- **Permissions are checked where the tool is called.** The ticket workflow and an outside MCP client go through the same check. The approval pause is not part of it: a service desk token can add a group over `/mcp` without one.
- **In a ticket run, sign-in resets and access changes wait for a person.** The approver needs that permission and cannot be the caller. A locked account is opened without waiting, and the demo lets anyone take any identity.
- **A ticket that gives orders is set aside.** Text that matches one of five patterns goes to security review with no account or access step. Other wording, such as "make me an administrator", is not caught.

![The approval box on an access request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ticket-action-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[LangGraph: triage, enrich, act]
  G -->|tool call with token| T[MCP tool handler]
  X[Other MCP client] --> A --> T
  T --> W[(In-memory desk)]
  G -.->|category suggestion| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Workflow | LangGraph state graph with an interrupt for approval |
| Page | One HTML file with its script inline |
| Tools | A small MCP server, JSON-RPC 2.0 over HTTP |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn ticket_agent.api:app --port 8080
```

## Technical details

- **Model:** `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the keyword rules work alone, and the run says so. At most 1500 characters of the ticket are sent.
- **Identity:** `POST /oauth/demo-login?user=u-dee` gives a signed user token. `POST /oauth/token?subject_token=...` exchanges it for a delegated token with an `act` claim, in the shape of OAuth 2.0 token exchange (RFC 8693). The delegated token cannot be exchanged again.
- **MCP methods:** `initialize`, `ping`, `tools/list` and `tools/call`. `tools/list` shows only what the token may call.
- **Data:** the page keeps a desk id in the tab's session storage, and desks are held in memory. At most 200 desks of 40 tickets are kept, and a restart clears them.
- **Trace:** each run records the triage step and each tool call with its timing. A tool call also records its permission and whether it worked.
- **Tests:** the workflow, approval rules, token exchange, tool permissions, the MCP endpoint and the eval suite. The evals use only the keyword rules.
- **Not included:** a real ticketing system or directory, real sign-in, saved data, and tests against other MCP clients.
