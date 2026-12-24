# AI token spend, chargeback and budget server

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-token-spend-chargeback-mcp-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-server-5B6B8C)](https://modelcontextprotocol.io/)

Finance gets one large bill for AI model use and cannot see which team caused it. This server
shows what each team spent and what the month is heading for. An AI agent can read those figures
and staff can ask for more budget, but approving a request takes someone other than the requester.

**Live demo: [agent-token-spend-chargeback-mcp-demo.tanglement.ai](https://agent-token-spend-chargeback-mcp-demo.tanglement.ai)**

All teams, people, prices and usage are invented.

![Budgets by team, with one team heading over its limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-token-spend-chargeback-mcp/docs/main.webp)

## Try it

1. Open the page. In the budgets table, risk-fraud has spent about half its $6,500 budget, yet its state is `at-risk`: the projected month end is $8,304.
2. Press **Run chargeback_report**. The three teams with direct spend each get a charge, a GL code and a share of the shared platform spend, and the spend spike is named.
3. Press **Try with a card number in the reason**. It is denied by the filter. Then press **request_budget_increase** to ask for $4,000 with a clean reason.
4. Press **Agent tries to approve**: denied. Press **Finance approves**: the budget stays the same. Press **Procurement approves**: the budget rises to $10,500.
5. Press **Show log + verify chain**, then **Tamper with entry**. The log now reports which entry was changed.

## What it does

| Part | What it does |
|---|---|
| Budgets by team | Budget, spend to date, projected month end and a state for each team |
| Chargeback for Finance | Direct spend plus a share of the shared pool, posted to a GL code |
| Ask for budget | A request from the risk team lead, with an amount and a reason |
| Approve | The same request seen by Finance, Procurement and a read-only agent |
| Audit log | The last eight entries and a check of the chain |
| MCP traffic | The last MCP call the page made, with its response. After an approval this is the budget refresh |

## Why it is built this way

- **The requester is refused as approver.** The server compares the caller's name with the name on the request. This holds per token: it cannot tell that two tokens belong to one person.
- **Above $2,500, one approval leaves the budget unchanged.** Finance and Procurement must both approve before the amount is added. The limit applies to each request alone, so several smaller requests need Finance only.
- **A read-only agent does not get the approval tool.** The tool is left out of its `tools/list`, and a direct call is denied by scope. This stops being true if the agent is given another token.
- **Changing a logged entry breaks the chain.** Each entry carries a SHA-256 hash of its content and of the entry before it. Removing the newest entry, or rebuilding the whole chain, is not detected.
- **A plain email address or card number in the reason is refused.** A card number means 13 to 19 digits that pass the Luhn check, in one run or split by single spaces or dashes. Names, an email address with a space in it, and a card number with dots, double spaces or more digits beside it can get through.

![A budget request that needs two approvals, and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-token-spend-chargeback-mcp/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] -->|JSON-RPC| M["/mcp endpoint"]
  A[AI agent with a token] -->|JSON-RPC| M
  M --> S[Service: scopes and approvals]
  S --> L[Ledger: cost, forecast, chargeback]
  L --> U[(Seeded usage in memory)]
  S --> H[Hash-chained audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Protocol | MCP tools over JSON-RPC 2.0 and HTTP POST |
| Page | One static HTML file with an inline script |
| Data | Python objects in memory, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-token-spend-chargeback-mcp
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8062
```

To use it from an agent, send `POST /mcp` with a bearer token from the table in `src/tokenledger/service.py`.

## Technical details

- **No model is called.** The figures come from fixed prices and arithmetic. An agent is a client of this server, not part of it.
- **Tools:** `get_budget_status`, `forecast_spend`, `chargeback_report`, `request_budget_increase` and `approve_budget_increase`. The server also answers `initialize` and `ping`.
- **Forecast:** the average of the last 7 days, carried to month end with a trend capped at 5% a day. The low and high values come from the spread of those 7 days.
- **Data:** 75 days of usage for four teams and three model price levels, from a fixed seed. "Today" is fixed at 17 December 2026.
- **Privacy:** the demo tokens are public, and visitors share one state. `/api/reset` clears it, and so does a restart.
- **Logging limit:** tool calls refused by a permission check or the filter are logged. A refused `tools/list` is not, nor is a call with an unknown tool, team or request, an amount out of range, or an already approved request.
- **Tests:** the approval rules, the filter, the chain, the shared-pool split and the MCP calls.
- **Not included:** sign-in, a real billing feed, and saved data.
