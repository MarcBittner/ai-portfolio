# maritime-agent-ga-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)
[![Vue 3](https://img.shields.io/badge/Vue-3-42b883.svg)](https://vuejs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6.svg)](https://www.typescriptlang.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-audit_log-336791.svg)](https://www.postgresql.org)

An AI assistant for a fleet-maintenance product, built the way a team would take it from beta to general availability. Crews and shore teams ask in plain words for a record, a report or a change to a maintenance job. The assistant works only inside the signed-in person's permissions and never writes anything itself: a change goes into an approval queue and only a person with write rights can accept it. The same tools are also served over MCP.

The second half of the page is the delivery side. Product and UX requests are broken into estimable tickets, the longest chain of remaining work gives the release date, a "what if this ticket slips" control shows the effect, and the release gate stays closed until the evaluation suite passes **and** Product, UX and QA have each signed off.

**Live:** https://maritime-agent-ga-desk-demo.tanglement.ai

All data is invented. No language model is called: the planner is rule-based, and the page says so. Token counts use 4 characters per token and the prices are illustrative.

## Try this (about 3 minutes)

1. Sign in as **Ben** (deckhand) and press *Which work orders are overdue*. The tool call is refused and the trace says why.
2. Switch to **Ana** (chief engineer), ask the same, then press *Complete WO-1003*. Nothing changes yet. Approve it in the queue and the work order and the audit trail change.
3. In the release board, slip ticket T8 by 10 business days. The plan ends after the target and the gate closes.
4. Try *Sign as Ben* on the QA sign-off: refused and logged. Sign Product, UX and QA as Ana and the gate opens (with the slip back at 0).
5. Press *Read the table* at the bottom to see the audit trail as stored.

## Technical details

- `src/GaDesk.Api`: C# / ASP.NET Core 8 minimal API. `Tools.cs` is the tool framework (scope check before every call), `Agent.cs` the loop, router and cache, `Store.cs` the approval queue, sign-offs and audit trail, `Mcp.cs` a JSON-RPC MCP endpoint at `/mcp`.
- `Ledger.cs`: Npgsql writer for the `audit_log` table, active when `DATABASE_URL` is set. The public demo host has no database, so it runs in memory and the page says which one it is using. The CI job starts PostgreSQL and the test that writes and reads the table runs against it.
- `Release.cs`: ticket graph, longest-path critical path, business-day dates, slip what-if, sign-off gate. `Evals.cs`: ten cases run live; the gate needs 90 percent.
- `web/src/main.ts`: the page logic in TypeScript (strict), compiled to `wwwroot/app.js` by `tsc` in the Docker build; Vue 3 is a vendored build.
- `tests/GaDesk.Tests`: xunit; `dotnet test tests/GaDesk.Tests`. `cd web && npm install && npm run typecheck` for the front end.
- Docker: listens on `$PORT`, `GET /health`.
