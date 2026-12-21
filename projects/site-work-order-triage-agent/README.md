# site-work-order-triage-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/site-work-order-triage-agent-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/site-work-order-triage-agent-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)

A small working version of a problem on industrial and construction sites: maintenance and build work orders pile up, some sit on machines that are locked out for safety, crews must do jobs in dependency order, and the old backend quietly reports the wrong jobs as overdue.

The service is C# / ASP.NET Core 8. An agent sits on top of it. You ask in plain words ("What must the crew do first in zone B?"), it calls tools to list orders, check lockout tags, order the work and flag overdue jobs, and it shows every tool call it made. It will not schedule work on a locked-out machine, or on a job that waits for one.

**Live:** https://site-work-order-triage-agent-demo.tanglement.ai

All data is invented. The agent's planner is rule-based: no language model is called, and the page says so.

## Try this (about 3 minutes)

1. Press **Zone B**. Read the plan, the jobs held by the lockout guardrail, and the tool trace underneath.
2. In **Debugging the existing backend service**, red rows are jobs the shipped overdue check missed (it compared dates, not times). The patch is shown under the table.
3. Read **Engineering fundamentals**: the topological sort with a priority queue, cycle detection, and the tests that pin each rule.

## Technical details

- `src/SiteDesk.Api`: minimal API (`/health`, `/api/orders`, `POST /api/agent`) and a static page.
- `Overdue.cs`: the shipped check and the patched check side by side.
- `Scheduler.cs`: Kahn's algorithm, O(V+E), ready work ordered by priority then due time; reports a dependency cycle.
- `Agent.cs`: tool-calling loop (`list_open_orders`, `check_lockout`, `schedule_crew`, `flag_overdue`) with a trace.
- `tests/SiteDesk.Tests`: xunit tests; run `dotnet test tests/SiteDesk.Tests`.
- Docker: listens on `$PORT`, `GET /health`.
