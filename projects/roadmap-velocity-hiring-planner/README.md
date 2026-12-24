# Roadmap Velocity and Hiring Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://roadmap-velocity-hiring-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)

A product team has promised dates to customers and does not know if it has the people to meet
them. This app forecasts each roadmap item from the team's past speed. It then shows what a
hire, a move or a deferral would gain and what it would cost.

**Live demo: [roadmap-velocity-hiring-planner.demo.tanglement.ai](https://roadmap-velocity-hiring-planner.demo.tanglement.ai)**

The team, customers and roadmap are invented.

![The roadmap with one broken customer promise and the forecast for each item](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roadmap-velocity-hiring-planner/docs/main.webp)

## Try it

1. Press **Reset sample data**. The red bar says "1 customer promise will not be kept on this plan". The item **Two-way ERP sync for purchase orders** is due Apr 9, 2027 and forecast for May 7, 2027, held up by Integrations.
2. Under **Trade-offs**, find "Hire one Integrations engineer to start in sprint 4" and press **Apply**. The item changes to "At risk", as the option said it would. The bar now says each customer promise holds, but the roadmap does not fit.
3. Press **Save as sent** under **Status report for leadership**. The draft now has a part that compares it with the saved report.
4. Press **Defer** next to **Demand forecast screen for planners**. The last item changes to "On track", and the draft report lists both changes.
5. Under **Team capacity and velocity**, move the first Mobile engineer to Integrations with the list next to the name. The bar warns that 2 promises will not be kept.

## What it does

| Part of the page | What it does |
|---|---|
| Roadmap, in priority order | Due date, forecast, status and the stream that holds each item up |
| Trade-offs | Up to four single changes that help one item. Late promised items come first, then other late ones, then those at risk |
| Status report for leadership | A draft written from the forecast, compared with the last saved one |
| Team capacity and velocity | Points wanted against points possible for each stream, with hires and moves |

## Why it is built this way

- **The dates come from past speed.** For each stream the forecast takes the last six sprints. It uses the median as the normal pace and the second worst as the slow run. An item that only fails in a slow run is "At risk". Six sprints is a small sample, so this is a guide and not a probability.
- **New people do not count in full on day one.** A hire starts in sprint 4 at the earliest and adds a quarter more each sprint until full strength. A moved engineer works at half speed for three sprints. These rates are fixed in the code, not measured.
- **Each option is worked out by running the plan again.** The app applies one change to a copy of the plan and compares the two forecasts. Applying the hire gave the result that was shown. It tries single changes only, so it can miss a good pair of changes.
- **The report uses the same forecast as the screen.** Its numbers, risks and decisions are written by code from the current plan. It compares statuses with the last saved report, so a date that slips inside the same status is not listed as a change.

![The trade-off options beside the draft status report after a hire was applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roadmap-velocity-hiring-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] -->|JSON| A[API in Program.cs]
  A --> F[Forecaster]
  A --> P[Planning: changes and options] --> F
  A --> R[StatusReport] --> F
  A --> S[Store]
  S --> D[(MariaDB)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript 5, Vite 6 |
| Service | C# on .NET 8, ASP.NET Core minimal API |
| Data | MariaDB through MySqlConnector |
| Tests | xUnit for the rules and the API, Vitest for the page's helper functions |

## Run it

Needs the .NET 8 SDK, Node 22 and a MariaDB server on port 3306. Create a database, a user and a password that are all named `planner`, or set `DATABASE_CONNECTION`. The service drops and creates its tables at each start, so use an empty database.

```bash
cd projects/roadmap-velocity-hiring-planner/web
npm ci
npm test
npm run build
cd ..
dotnet test tests/Planner.Tests
dotnet run --project src/Planner
```

Then open port 8080 on your machine. Set `PORT` to use another one.

## Technical details

- **Known fault:** while an item is late or at risk, a sixth open hire gives a server error. Cancelling a hire or **Reset sample data** clears it. If you reload first, the page has no buttons. Five hires work.
- **Data:** ten engineers, seven roadmap items and two-week sprints from January 2027. Visitors to the live demo share one plan.
- **Limits:** forecasts look 40 sprints ahead, and hires can start in sprint 4 to 12. Items are worked in strict priority order inside each stream. Dependencies between items are not modelled.
- **Saving:** changes are made one at a time, and a refused change returns its reason.
- **Tests:** they cover speed, priority order, the status rules, ramp-up, the cost of options, the earliest hire, and a saved change through the API with a real MariaDB.
- **Not included:** sign-in, import from a work tracker, salaries or hiring cost.
