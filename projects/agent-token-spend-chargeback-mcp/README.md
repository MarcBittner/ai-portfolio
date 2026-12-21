# agent-token-spend-chargeback-mcp

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/agent-token-spend-chargeback-mcp-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/agent-token-spend-chargeback-mcp-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An MCP server that tells an AI agent, and the Finance team behind it, who spent what on model tokens, what the month will cost, and who may change a budget in a regulated company.

## What it does

- **Budgets and forecasts.** Each team has a monthly token budget. The server projects month-end spend from the last seven days and flags teams that will go over before they do.
- **Chargeback.** Spend is posted to cost centres with GL codes. Shared platform spend is split by each team's share of direct spend, so Finance and Procurement see one number per team.
- **Controlled change.** An agent or a team lead can *ask* for more budget. Nobody can approve their own request, a read-only agent cannot approve at all, and anything above $2,500 needs Finance and Procurement.
- **Audit.** Every call, allowed or denied, goes into a hash-chained log. Edit one entry and the chain shows where it broke.
- **No personal data in requests.** A reason that contains an email address or a card number is refused and logged.

## Try it

1. Open the page. The budgets table shows `risk-fraud` as *at-risk*: it is under budget today but its spend jumped about 1.9x nine days ago.
2. **Run chargeback_report**: per-team charge with GL codes, shared pool allocated, spike named.
3. As the risk team lead, request $4,000. Try the card-number reason first: it is refused.
4. Click *Finance approves own request* (maker-checker) and *Agent tries to approve* (no approve scope): both denied. Then Finance, then Procurement: the budget rises only after both.
5. Show the audit log, then *Tamper with entry*: the chain reports the entry where it broke.
6. The panel at the bottom shows the raw JSON-RPC for each click. Point any MCP client at `POST /mcp` with a bearer token from the table in `service.py`.

## Run locally

```bash
cd projects/agent-token-spend-chargeback-mcp
./run.sh setup
./run.sh serve   # http://127.0.0.1:8062
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, one static page, no database; usage is seeded synthetic data (4 cost centres, 3 model price tiers, 75 days).
- `mcp.py`: JSON-RPC 2.0 over HTTP (`initialize`, `ping`, `tools/list`, `tools/call`). `tools/list` returns only the tools the caller's scopes allow. A denied call returns `isError: true` with the control that stopped it.
- `ledger.py`: cost from input and output token prices, budget state, forecast (7-day run rate, damped week-over-week trend, band = daily range), chargeback with shared-pool allocation, spike detection against a 30-day median.
- `service.py`: scopes (`read`, `request`, `approve`), team-scoped requests, maker-checker, two-role approval over the limit, Luhn-checked card filter.
- `audit.py`: SHA-256 chain over each entry and the previous hash.
