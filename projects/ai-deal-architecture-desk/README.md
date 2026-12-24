# AI deal architecture desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-deal-architecture-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![MCP](https://img.shields.io/badge/protocol-MCP-6E56CF)

A large company wants AI agents in its sales teams. Its CIO, security lead and AI council ask what
can go wrong, what the agents may touch, and why they should not build it themselves. This app helps
the solution architect answer all three from the same discovery notes.

**Live demo: [ai-deal-architecture-desk-demo.tanglement.dev](https://ai-deal-architecture-desk-demo.tanglement.dev)**

All companies, people, prices and product capabilities are invented.

![Discovery notes from a bank turned into a risk register with a verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-deal-architecture-desk/docs/discovery.webp)

## Try it

1. Open the page. The bank's notes are already assessed. The verdict reads **Do not promise yet**, naming your own model and training on customer data.
2. Press **Download architecture brief**. You get a file with the risk register, validation plan, reference architecture and three-year cost.
3. Open **2. Agent permissions (MCP)**. Keep **Research agent**, choose `send_email` under **Tool** and press **Call tool**. It is denied for a missing scope.
4. Choose **Follow-up agent**, call `send_email` again, then press **Approve** under **Waiting for a person**. The audit log shows the hold and the approval.
5. Open **3. Build or buy**. Buying is ahead for the bank. Set **Seller seats** to 20000 and press **Compare**: building comes out ahead.

## Screens

| Screen | What it does |
|---|---|
| Discovery and risk | Turns speaker notes into requirements, verdicts, validation tests and a diagram |
| Agent permissions (MCP) | Runs tool calls through scopes, a region rule, approval holds and an audit log |
| Build or buy | Compares three-year cost and value, and shows which assumption flips the answer |

## How the AI is kept honest

- **A model proposal must quote the customer.** The model reads the sentences no rule matched. A proposal is kept when its key is known and its quote is one of those sentences, word for word. The quote can be real and the label still wrong, so added rows are marked "model, check it".
- **The verdict comes from rules.** It is computed before the model is asked, and model rows do not change it. The rules match words, so a requirement phrased another way can be missed. Unmatched sentences are listed.
- **An agent's write waits for a named person.** Sending email is held until someone approves. The demo takes the name as typed and does not check who it is.
- **The audit log shows edits.** Each entry holds a hash of the one before. Someone who can rewrite the whole chain could still hide a change.

![Tool calls allowed, denied and held, with the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-deal-architecture-desk/docs/agents.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  M[MCP client] -->|JSON-RPC /mcp| A
  A --> R[Requirement rules and capability sheet]
  A --> G[Scope check, approval hold, hash-chained log]
  A --> T[Cost model]
  A -->|unmatched sentences| L[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Agent tools | A small MCP server: `initialize`, `ping`, `tools/list`, `tools/call` over HTTP |
| Model | Optional, behind an OpenAI-compatible gateway set by `LLM_GATEWAY_URL` |
| Page | Plain HTML, CSS and JavaScript |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn dealarch.app:app --port 8080
```

Then open `http://localhost:8080`. Without `LLM_GATEWAY_URL` the model button reports that no model answered and the rest works.

## Technical details

- **Privacy:** notes you type are not stored. If you press the model button, the unmatched sentences are sent to the model gateway. Do not paste real customer notes.
- **State:** audit logs live in memory, per browser tab, for up to 200 visitors. A restart clears them.
- **MCP limits:** no authentication, streaming or sessions from the protocol. The agent is picked with the `X-Agent` header, which a real deployment would replace with a signed token.
- **Cost model:** value is hours saved per seller, scaled by adoption, ramped over six months after go-live. Buying goes live in month 4. No discounting.
- **Data:** the capability sheet in `data.py` describes an invented platform. Check a real product's terms before using any answer.
- **Not included:** real CRM, email or call connections. Tool results are fixed sample text.
