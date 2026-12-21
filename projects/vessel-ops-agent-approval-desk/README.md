# vessel-ops-agent-approval-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/vessel-ops-agent-approval-desk-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/vessel-ops-agent-approval-desk-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)
[![Vue 3](https://img.shields.io/badge/Vue-3-42b883.svg)](https://vuejs.org)

A working version of an AI assistant for a fleet-maintenance product. Crews and shore teams ask in plain words for a record, a report or a change to a maintenance job. The assistant works only inside the signed-in person's permissions, and it never writes anything itself: a change goes into an approval queue and only a person with write rights can accept it. The same tools are also served over MCP, so a customer's own AI assistant can use them with the same checks.

The page has a second half for the people who ship it: product and UX requests broken into estimable tickets, the critical path to a general-availability date, a "what if this ticket slips" control, and a release gate that stays closed unless the evaluation suite passes.

**Live:** https://vessel-ops-agent-approval-desk-demo.tanglement.ai

All data is invented. No language model is called: the planner is rule-based, and the page says so. Token counts use 4 characters per token and the prices are illustrative.

## Try this (about 3 minutes)

1. Sign in as **Ben** (deckhand) and press *Which work orders are overdue*. The tool call is refused and the trace says why.
2. Switch to **Ana** (chief engineer), ask the same, then press *Complete WO-1003*. Nothing changes yet. Approve it in the queue and the work order and the audit trail change.
3. Ask the same overdue question twice: the second answer comes from the cache at zero cost. Tick the offline box and the route changes to the vessel-local model.
4. In the release board, slip ticket T8 by 10 business days. The plan ends after the target and the gate closes.

## Technical details

- `src/VesselDesk.Api`: C# / ASP.NET Core 8 minimal API. `Tools.cs` is the tool framework (scope check before every call), `Agent.cs` the loop, router and cache, `Store.cs` the approval queue and audit trail, `Mcp.cs` a JSON-RPC MCP endpoint (`initialize`, `tools/list`, `tools/call`) at `/mcp`.
- `Release.cs`: ticket graph, longest-path critical path, business-day dates, slip what-if. `Evals.cs`: ten cases run live; the gate needs 90 percent.
- Token cost: the router picks small, large or vessel-local model by plan size and offline flag; the prompt carries only the tools a plan uses (the page shows both counts); read-only answers are cached and the cache is dropped when an approval changes data.
- `wwwroot/index.html`: Vue 3 (vendored build, no build step), plain JavaScript.
- Storage is in memory; there is no PostgreSQL in this demo.
- `tests/VesselDesk.Tests`: xunit; run `dotnet test tests/VesselDesk.Tests`.
- Docker: listens on `$PORT`, `GET /health`.
