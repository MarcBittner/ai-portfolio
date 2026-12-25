# Facility risk work queue and weekly review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://facility-risk-dispatch-improvement-loop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)

A facilities team that looks after a hospital, a plant and a store has three kinds of risk at
once: unsafe equipment, sterilizer loads that missed their settings and machines wearing out.
This demo puts them in one ranked queue and adds a weekly review of how the team is doing.

**Live demo: [facility-risk-dispatch-improvement-loop.demo.tanglement.ai](https://facility-risk-dispatch-improvement-loop.demo.tanglement.ai)**

All data is invented. No language model is used.

![One ranked queue across three sites](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/facility-risk-dispatch-improvement-loop/docs/main.webp)

## Try it

1. Press **Hospital**. The queue shows that site's work, and the column **Why it ranks here** gives the reason for each item.
2. Press **All sites**. The plant's unguarded pinch point ranks first.
3. Scroll to the sterilizer table. CY-2202 and CY-2203 are marked for quarantine, with the failed checks named.
4. Scroll to the weekly review and read its three findings and the countermeasure for each.

## What it does

| Part | What it does |
|---|---|
| Ranked queue | Safety requests, quarantined loads and machines due for service, filtered by site |
| Sterilizer cycles | Release or quarantine for each cycle, with reasons for a quarantine |
| Predictive maintenance | Weekly readings and a band for each asset, with weeks to the limit where there is a figure |
| Weekly improvement review | Six weeks of numbers, with findings and countermeasures |

## Why it is built this way

- **The rank is a sum you can check.** A safety request scores 100, plus 10 for each severity step, plus a site weight. Quarantines and service items start lower. Equal scores are ordered by reference. The severity is taken as given.
- **A load that misses one of four checks is quarantined.** The checks are temperature, hold time, pressure and the chemical indicator. The limit: it checks only these four, against one fixed specification.
- **A rising trend can put a machine in the queue.** The slope of a line fitted through the weekly readings divides the gap from the last reading to the limit. A result of six weeks or less queues the machine, and two or less marks it act-now. A sudden failure or a recent turn upward may give no warning.
- **Findings come with a countermeasure written in advance.** An upward trend across the six weeks in lead time or reopened tickets raises one. So does an unreviewed AI-assisted change in the last week. Deploy counts are shown but not judged.

![Sterilizer cycles and the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/facility-risk-dispatch-improvement-loop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[ASP.NET Core API]
  A --> Q[Queue ranking]
  A --> C[Sterilizer check]
  A --> M[Maintenance trend]
  A --> W[Weekly review]
  Q --> C
  Q --> M
  S[Sample data in code] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language and API | C# on .NET 8, ASP.NET Core minimal API |
| Page | One HTML file with its script inline |
| Data | Fixed sample data in the code |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/facility-risk-dispatch-improvement-loop
dotnet test tests/FacilityDesk.Tests
dotnet run --project src/FacilityDesk.Api
```

Then open http://localhost:5000.

## Technical details

**The sterilizer specification.** At least 132 C, a 4 minute hold, 200 kPa and an indicator that changed. These numbers are sample settings, not clinical guidance.

**The API.** `/api/dispatch` takes an optional `site` and answers 404 for an unknown one. `/api/sterilizer`, `/api/assets` and `/api/improvement` return the other three parts.

**Data and privacy.** Three sites, four assets, three cycles, four requests and six weeks of numbers are fixed in the code. The page only reads, so visitors cannot change them, and there is no sign-in.

**Tests.** The xUnit tests include the act-now and stable bands, some sterilizer failures, the first place in the queue, the site filter and the review's findings.

**Not included.** Sensor feeds, work order systems, closing a ticket, user accounts and storage.
