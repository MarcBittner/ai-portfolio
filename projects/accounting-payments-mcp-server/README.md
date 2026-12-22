# accounting-payments-mcp-server

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://accounting-payments-mcp-server-demo.tanglement.dev

![invoices, agent tools, a charge waiting for approval and the MCP traffic](docs/screenshot.png)

A business that takes payments inside its accounting software wants an AI assistant to chase unpaid invoices. That is only safe if the assistant cannot see card numbers, cannot use tools outside its job and cannot move money by itself. This demo is the server that sits between the assistant and the books and enforces those three rules. All customers, invoices and cards are invented.

## Try it
1. Press **1. Chase an overdue invoice**. **MCP traffic** shows the agent listing invoices over 30 days late, reading INV-2041 and creating a payment link.
2. Press **2. Charge the card on file**. The charge does not run; it appears under **Waiting for approval**. Press **Approve**: INV-2042 turns to *paid, posted to Sage*.
3. Press **3. Card number in chat**. The support agent tries to put a card number in a ticket. The call is blocked, and the **Audit log** shows *[card number removed]*.
4. Press **4. Hidden instruction in a memo**. The memo on INV-2044 tells AI assistants to refund a payment. The scripted agent obeys, and the server refuses because a collections agent has no refund tool.
5. Set **Agent role** to *Controller agent*, choose `refund_payment` under **Or call one tool** and press **Call tool**. A $25.00 refund now waits for approval.

**Reset data** starts over.

## Why it is built this way
- The rules live in the server, not in a prompt. A model that is fooled by text in an invoice still cannot call a tool its role does not have.
- Money moves only after a person approves it, and no approval tool exists on the agent side. Asking twice for the same charge gives one approval and one payment.
- Card numbers are checked before anything else, in every argument including free text, so they are removed before they can reach a log or a record.
- Every call goes through one path and is logged, including the refused ones.

## Technical details
- Python 3.11. MCP server built on the official `mcp` SDK (streamable HTTP, stateless) at `/mcp`, mounted in FastAPI. SQLite in memory with parameterised queries.
- Seven tools with JSON Schema inputs that reject unknown fields, three documentation resources and one prompt.
- `GET /api/agent-config/{role}` returns an MCP tool entry (server URL, allowed tools, headers) in the shape Azure AI Foundry agents take.
- Tests (pytest): role limits, schema checks, card number blocking, approvals, and a full session with the official MCP client. CI runs them with ruff.
- Not included: no language model (the numbered buttons are scripted MCP calls), no Azure resources, and the Foundry entry has not been run against a live Foundry project. No payment processor or accounting system is connected. Agent keys are public demo values, the approval buttons have no user login, all visitors share one data set, and data resets on restart. This is not a PCI DSS assessment.
- Run it: `pip install -e . && uvicorn paymcp.api:app` then open http://127.0.0.1:8000
