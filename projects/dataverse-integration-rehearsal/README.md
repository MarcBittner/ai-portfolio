# Dataverse Integration Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dataverse-integration-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core 8](https://img.shields.io/badge/ASP.NET_Core-8-512BD4?logo=dotnet&logoColor=white)

An architect has to choose how orders get from the ERP into Dataverse, and price it, before it has ever run.
A wrong choice shows up on go-live night as missing orders, duplicates and a load that runs too long.
This app plays every row of the load through a design first, then finds the cheapest design that survives.

**Live demo: [dataverse-integration-rehearsal-demo.tanglement.dev](https://dataverse-integration-rehearsal-demo.tanglement.dev)**

All jobs, tables and logs are invented.

![A nightly order load that fails its rehearsal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dataverse-integration-rehearsal/docs/screenshot.png)

## Try it

1. The page opens on **Nightly sales orders** with a common first draft. It reads **Do not sign off this design**: 12,480 changes missing, 1,937 duplicate records, and a last row at 03:32 instead of 02:30.
2. Under **What goes wrong**, press **Show one record** next to the duplicates. Two workers look for the same order, neither finds it, and both create it.
3. Press **Find the cheapest design that passes**. It costs 17.5 build days. The table **Why each part is in it** shows what breaks on the same job without each part.
4. Press **Use this design**. The panel turns green, the last row lands at 22:55, and the chart keeps the old design as a second line.
5. Under **What would make it cheaper**, press **Try it** next to *2 application users are allowed*. The advice drops to 11 days, because the plug-in no longer has to be rewritten.

## What it does

| Part | What it does |
|---|---|
| The design | Route, write pattern, rows per call, parallel workers, plug-in logic, order, and what happens on a 429 or a failed row |
| The job | Volume, time allowed, plug-in time, client rules, and the faults to rehearse: lost replies, an outage, rows ahead of their parent |
| Measure plug-in time from a trace log | Reads a pasted or uploaded Plug-in Trace Log export and works out the time per saved row |
| What goes wrong | Missing, duplicate, old and late rows, each with one record traced call by call |
| What limits the speed | Rows a second allowed by each limit, next to the speed needed |
| Download decision record | A Markdown file with context, decision, estimate, rejected alternatives, assumptions and runbook |
| Limits, timings and build days | Every number behind the result, open to change |

## Why it is built this way

- **It counts rows, not opinions.** Each change is sent, refused, retried and written on a virtual clock. Duplicates and old values are counted in the resulting table, not estimated by formula.
- **The limits work as a sliding window.** Each application user has 6,000 requests, 20 minutes of execution time and 52 calls at once per five minutes.
- **One bad row sinks its batch.** `UpsertMultiple` is treated as one transaction, so the failed call is cut in half until the bad row is alone, parked and replayed.
- **The advice has to pass the same run.** Designs are tried from the fewest build days upward, and the first one that survives the rehearsal wins. If none does, the page says which client rule would have to change.
- **Nested plug-in time is not counted twice.** A step at a deeper level already sits inside the outer step's duration, so the log reader leaves it out.

![The cheapest design that passes, and what breaks without each part](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dataverse-integration-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|job, design, limits| P[Program.cs: API]
  P --> C[Check.cs: input rules]
  P --> S[Simulator.cs: event by event run]
  P --> A[Advisor.cs: cheapest design] --> S
  A --> L[Limits.cs: speed limits and build days]
  P --> R[Report.cs: findings and decision record] --> L
  P --> T[TraceLog.cs: plug-in time]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on .NET 8, ASP.NET Core minimal API |
| Page | HTML, CSS and JavaScript modules, no build step |
| Tests | xUnit, with `WebApplicationFactory` for the API |

## Run it

Needs the .NET 8 SDK.

```bash
dotnet test tests/Rehearsal.Tests
PORT=8080 dotnet run --project src/Rehearsal -c Release
```

Or with Docker: `docker build -t rehearsal . && docker run -p 8080:8080 rehearsal`

## Technical details

- **Privacy:** the browser holds your inputs. Jobs and logs are not written to disk. Recent advice stays in memory, up to about 100 jobs, until the app stops.
- **Limits of the model:** it does not connect to Dataverse. It plans for one web server and does not check the daily request allowance of application users. **Row written alone**, **Row written in bulk**, the other timings and the build days are estimates: replace them with measurements.
- **Simplified:** the cloud flow writes one row per action, on one connection. The wait after a 429 is the time until usage falls to 90% of the limit. A parked row is replayed at most 12 times. The run time of a catch-up job is not rehearsed.
- **Size:** up to 300,000 row changes per job, 72 hours of virtual time, 2 MB per log.
- **Tests:** hand-worked cases for each limit, lost replies, order, failed batches, outages, the flow allowance, the log reader and the advice for all three sample jobs.
- **Not included:** sign-in, saved projects, dual-write and virtual tables.
