# Partner Integration Sprint Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partner-integration-sprint-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A software manager with three teams needs to know if the sprint plan can work, and which
promised date it breaks. This app plans the sprint from a ranked list of work and forecasts
when each roadmap objective will finish.

**Live demo: [partner-integration-sprint-planner-demo.tanglement.dev](https://partner-integration-sprint-planner-demo.tanglement.dev)**

The teams, work items and dates are invented.

![The roadmap cards above the list of problems in the sprint plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-integration-sprint-planner/docs/main.webp)

## Try it

1. Press **Reset sample data**. The heading reads "Problems in this sprint plan: 3". The bank payments and foreign exchange objectives are each late by 1 sprint.
2. Press **Plan sprint by priority**. The problem count drops to 0 and the four objectives read **On time**. Each item left out of the sprint shows its reason.
3. In the row **PAY-101**, change **Delegated to** to the other engineer Payment services engineer. That person now has 10 points and room for 7, and the same two objectives slip by a sprint.
4. Press **Plan sprint by priority** again. Then, under **Team capacity this sprint**, set **Days available (of 10)** to 6 for the first Screening engineer. The screening objective reads "No date: SCR-201 fits nobody", because no one on that team has room for 5 points.

## What it does

| Part of the page | What it does |
|---|---|
| Roadmap | Target date, forecast date and open points for each objective |
| Problems in this sprint plan | Blocked work, missing owners, missing dependencies and overloaded engineers |
| Work plan | Ranked items. You can raise one, take it out of the sprint or delegate it |
| Team capacity this sprint | Days available, and points committed against room, for each engineer |

## Why it is built this way

- **The forecast comes from the work plan.** The same `Fill` rules that plan this sprint also fill the later ones, so a change in the plan moves the dates. It looks 12 sprints ahead. An item that does not land by then gives its objective no date.
- **An item is planned after the item it needs.** The planner also skips blocked work and work that fits no one on its team. This holds for the button only. By hand you can still commit an item without its dependency, and the page lists that as a problem.
- **Overload is reported, not refused.** A manager may overload someone on purpose, so the change is saved and flagged. The forecast then assumes the extra work rolls to a later sprint. Pressing the plan button replaces what you delegated by hand.
- **Work stays inside its team.** The server refuses an owner from another team, not only the page. Capacity is still a plain rule, 0.8 points per day available. It does not know who is good at what.

![Two engineers over capacity and two objectives late after a manual change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-integration-sprint-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] -->|JSON| A[Minimal API in Program.cs]
  A --> P[Planner: Fill, Check, Roadmap]
  A --> S[Store]
  S --> D[(SQLite file)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML file with its own script, no build step |
| Service | C# on .NET 8, ASP.NET Core minimal API |
| Data | SQLite through Microsoft.Data.Sqlite |
| Tests | xUnit, with the API started in memory by WebApplicationFactory |

## Run it

Needs the .NET 8 SDK. No database server or key is needed. The first `dotnet` command prints the address to open and keeps running, so stop it or use a second terminal for the tests.

```bash
cd projects/partner-integration-sprint-planner
dotnet run --project src/SprintPlanner.Api
dotnet test tests/SprintPlanner.Tests
```

## Technical details

- **Data:** a fixed sample of 14 items, 6 engineers and 4 objectives. It is written again at each start, so changes are lost on a restart. The `Database` setting picks the SQLite file. Without it the file goes to the temporary folder.
- **Sharing:** visitors to the live demo share one plan, and one person's change shows for the next. Requests run one at a time behind a lock.
- **Limits:** a sprint is two weeks and the current one is always sprint 14. An item cannot be split between engineers. The problem list flags a dependency that is outside the sprint. It does not flag one that is inside the sprint but itself blocked.
- **Tests:** they cover the starting problems, planning by priority, lost capacity, delegation outside a team, and dependency order.
- **Not included:** sign-in, import from a work tracker, and a second roadmap.
