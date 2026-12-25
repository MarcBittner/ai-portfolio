# Site work-order triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-work-order-triage-agent-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET-Core-512BD4)](https://dotnet.microsoft.com)

A site crew has a pile of work orders. Some sit on machines that are locked out for safety, some
wait for other jobs, and the old system reports late jobs as fine. This app takes a short request
and answers with a plan: what to do first, and what to leave alone.

**Live demo: [site-work-order-triage-agent-demo.tanglement.ai](https://site-work-order-triage-agent-demo.tanglement.ai)**

The site, machines, people and orders are invented.

![The zone B plan with the held jobs and the tool trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-work-order-triage-agent/docs/main.webp)

## Try it

1. Under **1. Ask the agent**, press **Zone B**. The answer says to start with WO-1001, with two orders scheduled, two held for lockout and one overdue.
2. Read **Held by guardrail**. Here each held order names the machine and the lockout tag. **Tool trace** shows each step the app took and what came back.
3. Press **Electrical in zone C**. The plan shrinks to one overdue order.
4. Scroll to **2. Debugging the existing backend service**. Red rows are jobs the old check missed and the new one catches.
5. Type "electrical work in zone B" in the box and press **Ask**. The plan holds WO-1002 alone, although it waits on a mechanical job that the request left out.

## What it does

| Part | What it does |
|---|---|
| Ask the agent | Takes at most one zone and one trade from your words, then shows a plan, the held orders and the tool calls |
| Overdue table | Lists the open orders with the old and the new overdue result, and the one line patch |
| Engineering fundamentals | A short table of the methods behind the service |

## Why it is built this way

- **A locked-out machine's orders are held, not planned.** The `check_lockout` step looks up the machines of the orders it picked up. Orders on a locked one go to the held list with the tag holder. The limit: the lockout state is fixed sample data, not read from a real tag system.
- **A job waiting on a held job is held too.** The loop remembers what it held and checks each later order's prerequisites against that list. The limit: the held job must be part of the same request and come earlier in the list.
- **Prerequisites go first.** A topological sort releases an order once its prerequisites in the plan are placed, then picks by priority and due time. The limit: a prerequisite outside your zone or trade filter is not considered.
- **Late means past the due time.** The old check compared calendar dates, so a 06:00 job looked fine at 14:00. The new one compares date and time. The limit: the site clock is fixed at 2026-03-10 14:00.
- **The planner is plain rules.** No language model is called, and the page says so. It looks for zone A, B or C and for one of four trade words, even inside a longer word. The limit: it keeps one zone and one trade, so "zone A and zone C" plans zone A alone, and "zone D" plans across the whole site.

![The overdue table, old result beside new result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-work-order-triage-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] -->|request text| A[POST /api/agent]
  A --> L[list_open_orders]
  L -->|orders found| C[check_lockout]
  C --> S[schedule_crew]
  S --> O[flag_overdue]
  O -->|plan, held orders, trace| P
  P --> R[GET /api/orders]
```

## Stack

| Layer | Choice |
|---|---|
| Language | C# on .NET 8 |
| Web | ASP.NET Core minimal API |
| Page | One static HTML file with its own script |
| Tests | xUnit |
| Packaging | Dockerfile |

## Run it

You need the .NET 8 SDK. From this folder:

```sh
dotnet test tests/SiteDesk.Tests
dotnet run --project src/SiteDesk.Api
```

Then open http://localhost:5000. If that port is taken, set `ASPNETCORE_URLS` to another address.

## Technical details

- **Code.** `Agent.cs` runs the planner and records the trace. `Scheduler.cs` uses Kahn's algorithm with a priority queue and reports a dependency cycle. `Overdue.cs` keeps the old and new checks side by side. `Domain.cs` holds the sample data.
- **Endpoints.** `GET /health`, `GET /api/orders` and `POST /api/agent`. A request that is blank or longer than 300 characters gets a 400 reply.
- **Privacy.** The app has no database and calls no outside service. It has no sign-in.
- **Tests.** Seven tests cover the date bug and its fix, finished orders, dependency order, a cycle, the lockout hold, a held prerequisite and the trade filter.
- **Not included.** Editing orders, assigning people, calendars, a real maintenance system, and a language model.
