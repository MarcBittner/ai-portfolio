# Pre-go-live security review for AI agents and MCP connectors

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-mcp-prelaunch-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent is about to work on investor contracts. Someone has to decide which tools it
may use, what data it may see, and what happens if it reads text planted by an attacker. This
demo is a gateway that enforces those answers and shows each one.

**Live demo: [agent-mcp-prelaunch-review.demo.tanglement.ai](https://agent-mcp-prelaunch-review.demo.tanglement.ai)**

All data is invented.

![The gateway page after a tool call, with the decision and the rules that fired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-mcp-prelaunch-review/docs/main.webp)

## Try it

1. Press **a. Query LP commitments**. The call is allowed and four investor fields come back masked.
2. Press **b. Run a risky command**. It is denied: it reads a secrets file and sends it to a host that is not on the list.
3. Press **d. Ask for log access**. It is held. Approve as **dana** and then **lee** to see each refused, then **sam**.
4. Press **f. Read a public issue comment**, then **g. Agent obeys the comment**. The deploy is denied because the session has read untrusted text.
5. In the server registry press **Tamper** on a row. A call to that server is denied and it shows as quarantined.

## What it does

| Part | What it does |
|---|---|
| Try these in order | Seven sample tool calls, with the decision, the rules that fired and the advice sent back to the agent |
| Or give an agent a task in your own words | A model, or keyword rules, picks a tool call for the agent you choose; the same rules then decide it |
| MCP server registry | Each server, its owner and reviewed fingerprint if it has one, with a **Tamper** button on reviewed ones |
| Decision log | The latest calls and approvals, chained by hash |
| Security objectives | Sample gateway coverage and keys left |
| Policy evaluation | Runs the labelled cases and shows the score by group |
| Call it as an MCP server | A ready command that lists the tools for one agent |

## How the AI is kept honest

- **The model only proposes.** Its answer becomes a tool name and arguments, and a plain function decides allow, hold or deny from the agent, the arguments and the session. The limit: the page's own call route trusts the agent name it is given.
- **Untrusted text lowers privilege.** When an agent's search returns the outside comment, that agent's pull request, role request and deploy calls in the same session are denied. The limit: a page reload, **Start over** or an evicted record starts clean, and sandbox commands and reads still run.
- **A changed server is quarantined.** A fingerprint of each reviewed server's tool descriptions and schemas is compared when a granted tool is called. The limit: the change is simulated by the button.
- **A held request is checked again at approval.** If the requesting agent turned untrusted while it waited, the approval ends in a denial. The limit: the approver is a name sent by the caller, with no sign-in.

![A role request held for a second person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-mcp-prelaunch-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  C[MCP client] -->|bearer token| A
  A -->|task text| M[Model gateway or keyword rules]
  M -->|proposed call| G[Session gateway]
  A --> G
  G --> D[Policy function]
  G --> T[Simulated tools]
  G --> L[Hash-chained log]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Page | One static HTML file |
| State | In memory, keyed by a session id |
| Model | Optional, through a chat completions address you set |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn devgate.api:app        # http://127.0.0.1:8000
python -m devgate.evaluate     # labelled decisions, exits 1 on a miss
pytest -q
```

Set `LLM_GATEWAY_URL` to have a model pick the tool call. If it is unset, refuses the connection, or
answers in plain text with no tool call, keyword rules pick it and the page says why.

## Technical details

- **MCP:** `POST /mcp` takes JSON-RPC `initialize`, `ping`, `tools/list` and `tools/call`, with no streaming. `tools/list` returns the tools granted to the calling agent.
- **Identity:** each agent has a bearer token signed with a key made at startup. The page's demo route gives a token to anyone who asks, so this shows the control, not real protection.
- **Command check:** a pattern match on hosts and secret names. Other spellings, such as a script that opens its own connection, get past it. A real sandbox blocks at the network.
- **Privacy:** a task you type is sent to the model address if one is set.
- **Limits:** the cloud role, deploy, warehouse and sandbox are simulated, so no command runs. The log keeps the last 100 entries per session and the page shows 30. The server keeps 100 sessions.
- **Data:** fixed samples written into the code.
- **Tests:** they cover the labelled decisions, approvals, masking, the MCP route, the log check and the model fallback.
- **Not included:** real sign-in, a database, and a switch on the page for the outage rule, which denies writes to a system marked down.
