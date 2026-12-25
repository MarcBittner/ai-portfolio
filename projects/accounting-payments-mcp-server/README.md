# Payment tools that an AI agent can use with limits

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://accounting-payments-mcp-server.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A business wants an AI assistant to chase unpaid invoices, but not to see card numbers or
move money on its own. This app is the server between the assistant and the books, using the
Model Context Protocol (MCP).

**Live demo: [accounting-payments-mcp-server.demo.tanglement.ai](https://accounting-payments-mcp-server.demo.tanglement.ai)**

All customers, invoices and cards are invented. No money moves.

![Invoices, agent tools and a charge waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/accounting-payments-mcp-server/docs/main.webp)

## Try it

1. Press **1. Chase an overdue invoice**. **MCP traffic** shows late invoices listed, one read and a payment link made.
2. Press **2. Charge the card on file**, then **Approve**. The invoice turns paid and posted.
3. Press **3. Card number in chat**. The call is blocked and the **Audit log** shows the number removed.
4. Press **4. Hidden instruction in a memo**. The scripted agent obeys the memo, and the server denies the refund to this role.
5. Set **Agent role** to Controller agent, pick `refund_payment` under **Or call one tool** and press **Call tool**. A $25.00 refund waits for approval.

## What it does

| Part | What it does |
|---|---|
| Invoice table | Invoices, their accounting system, saved card and status |
| Agent | Three roles, their tools, four scripted runs and a single-call box |
| Waiting for approval | Charges and refunds that wait for **Approve** or **Reject** |
| Traffic and audit | MCP tool calls with their answers, and the last 100 logged entries |
| Reset data | Starts the invented data over |

## Why it is built this way

- **The role decides the tools.** The server checks the role on each tool call, not a prompt. A collections agent has no refund tool. The demo keys are public, so anyone can pick a role.
- **Charges and refunds wait for approval.** No agent tool approves them. The approval web address has no login, so an agent able to send web requests to it could. While a charge waits, the same call returns it.
- **Card numbers are filtered first.** In the text of a tool call, a run of 13 to 19 digits that passes the card check digit is removed, split by single spaces, dots or hyphens or not at all. A card next to other digits, or spaced another way in free text, can pass.
- **Refused tool calls are logged too.** Calls the server rejects before they reach the gate, such as oversized requests, are not.

![A blocked card number in the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/accounting-payments-mcp-server/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Agent or page] -->|MCP over HTTP| S[MCP server at /mcp]
  S --> G[Gate: card filter, role, schema, approval]
  G --> D[(SQLite in memory)]
  G --> L[(Audit log in memory)]
  H[Person] -->|Approve or Reject| G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Protocol | The official `mcp` library, streamable HTTP, stateless |
| Checks | `jsonschema` |
| Data | SQLite in memory |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/accounting-payments-mcp-server
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn paymcp.api:app --port 8080
```

Open http://127.0.0.1:8080. The MCP endpoint is `/mcp`.

## Technical details

- **Tools:** seven, with JSON schemas that reject unknown fields. There are also three documentation resources and one prompt.
- **Agent setup:** `GET /api/agent-config/{role}` returns a tool entry with the server address, allowed tools and a demo key. It has not been run against a live agent service.
- **Model:** there is none. The numbered buttons send scripted MCP calls.
- **Data:** shared by all visitors and lost on restart. SQL values are passed as parameters.
- **Tests:** role limits, schema checks, card blocking, approvals and a session with the official MCP client.
- **Not included:** a payment processor, an accounting system or user sign-in. This is not a PCI DSS assessment.
