# Maritime Maintenance Agent Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maritime-agent-ga-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

Crews and shore teams keeping a fleet maintained want to ask for a record or a change in plain
words, without an assistant writing on its own. This app answers within the chosen person's
permissions, queues each change for approval, and tracks what is left before general release.

**Live demo: [maritime-agent-ga-desk-demo.tanglement.ai](https://maritime-agent-ga-desk-demo.tanglement.ai)**

All data is invented. No language model is called: a keyword planner picks the tools.

![A proposed work order change waiting in the approval queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maritime-agent-ga-desk/docs/main.webp)

## Try it

1. Press **Reset demo data**. As Ben, press **Which work orders are overdue**. The tool call is denied.
2. Switch **Signed in as** to Ana, press it again, then press **Complete WO-1003**. The work order stays open. Press "Approve as ana" and it turns to Done.
3. On the release board, keep ticket T8, type 10 in the box after "slips by" and press **Recalculate**. The plan ends 2027-01-26, after the target.
4. Switch to Ben and press the QA button "Sign as ben": it is refused. Set the slip to 0 and press **Recalculate**. Switch to Ana and sign for Product, UX and QA. The gate reads ready.
5. Press **Read the table**. On the live address it says no database is configured.

## What it does

One page with five parts.

| Part | What it does |
|---|---|
| 1. Ask the agent | Answers a question and lists each tool call, its result and an illustrative cost |
| 2. Approval queue | Proposed changes, work orders and the audit trail |
| 3. Same tools over MCP | Offers the tools to outside clients at a JSON-RPC endpoint, `/mcp`, and runs one report through it from a button |
| 4. Release board | Tickets, critical path, a slip what-if, sign-offs and evaluation cases |
| 5. Stored in PostgreSQL | Reads the newest stored audit lines when a database is set |

## Why it is built this way

- **The assistant proposes and a person approves.** Its write tool queues a change, and the work order changes on approval. The limit: there is no sign-in, so one person can pick Ana and both propose and approve.
- **Permission is checked before a tool runs.** The chat and the MCP endpoint go through the same check. The limit: the name from the page or a request header is trusted, and an MCP call without one runs as Ben.
- **The release gate runs the evaluation cases itself.** It needs a 90 percent pass rate, a plan inside the target date and three sign-offs. The limit: one person with write rights can give all three, and the cases test keyword rules.

![The release board with a slipped ticket, critical path and sign-offs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maritime-agent-ga-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core API]
  A --> G[Keyword planner]
  G --> T[Tools with permission check]
  T --> S[(State in memory)]
  S -->|audit lines, if set| P[(PostgreSQL)]
  A --> R[Release plan and evals]
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, ASP.NET Core minimal API |
| Screen | A static page with its logic in TypeScript and `vue.global.prod.js` kept in the repository |
| Data | In memory; with `DATABASE_URL` set, audit lines also go to PostgreSQL through Npgsql |
| Tests | xUnit, and a TypeScript type check |

## Run it

Needs the .NET 8 SDK and Node. Run these from `projects/maritime-agent-ga-desk`, then open http://localhost:8080.

```bash
cd web && npm install && npm run build && cd ..
dotnet test tests/GaDesk.Tests
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/GaDesk.Api
```

To keep audit lines in PostgreSQL, set `DATABASE_URL` to the URL of a throwaway PostgreSQL database. The tests and **Reset demo data** empty the `audit_log` table.

## Technical details

- **Planner:** it matches letters, not meaning. With a work order number, text holding "done", "close", "complete" or "finish" asks to complete it, even inside a question or a longer word. The permission check still applies.
- **Offline switch:** an answer not taken from the cache is labelled `vessel-local` with zero cost. No model runs.
- **Plan:** longest chain of remaining work over the ticket graph, counted in business days. Holidays are not modelled.
- **State:** shared by all visitors and lost on restart. The date is fixed at 2026-12-20.
- **Tests:** xUnit tests cover permissions, the approval queue, the cache, MCP, the release plan, sign-offs and the evaluation cases. One test writes to PostgreSQL when `DATABASE_URL` is set.
- **Not included:** sign-in, a language model, stored work orders.
