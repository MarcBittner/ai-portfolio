# Paying customers for helping the power grid

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://demand-response-settlement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Factories, cold stores and battery owners get paid when they help the power grid on a hot day. The
company that pools them has to register each site, declare how much it can deliver, and work out
what each customer is owed. This desk does those three jobs and shows where the money does not add up.

**Live demo: [demand-response-settlement-desk-demo.tanglement.dev](https://demand-response-settlement-desk-demo.tanglement.dev)**

Companies, meters and prices are invented, and the market rules are simplified.

![The sites and the market programs each one is registered in](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demand-response-settlement-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **1. Enrollment**, find **Standby generator B** and press **Check** under the emergency capacity program. It is blocked: no emergency run permit.
2. Press **Record permit**, then **Submit registration**. The market times out and the request stays pending. Press **Submit registration** again. The site is accepted with one reference.
3. Open **2. Availability** and press **Add outage**. The form already holds 200 kW lost on the yard battery. A shortfall of 170 kW appears. Press **Send declaration** to tell the market.
4. Open **3. Settlement** and press **Calculate settlement**. One site matches the market statement, one is held for a missing meter reading, and one differs by $13.79, with a reason.
5. Press **Load readings**, then **Calculate settlement**. The held site is now settled. Press **Trace** on the line that differs to see its baseline days, hours and money lines.

## Screens

| Screen | What it does |
|---|---|
| 1. Enrollment | Checks each site against each program's rules and registers it with the market |
| 2. Availability | Outages, what is left to deliver, and what the market was last told |
| 3. Settlement | What each site earned, compared with the market's statement, with a trace |

## Why it is built this way

- **A missing meter reading holds that site's payment.** The other sites are still settled. The desk does not estimate the gap. It does trust what is loaded: a file with a new value for an hour replaces the old one without a second look.
- **Submitting again after a timeout does not register a site twice.** The request carries a key made from the site and the program, and the market answers a known key with the same reference. This market is simulated inside the app, and it loses its first reply on purpose.
- **Program rules are rows in the database.** Minimum size, notice, meter interval, baseline days and prices come from the `programs` table. A new kind of rule, or another baseline method, needs code. No screen edits the rules.
- **Each settlement run is added and marked.** Earlier runs stay, and each stores a fingerprint of the program rules, meter readings and committed kW. The customer's share is not part of the fingerprint. **Reset sample data** clears the runs.
- **One known mistake in the market statement is recognised.** The desk calculates again with the earlier event day left in the baseline. If that explains the difference, it says so. For other differences it reports no known cause.

![The settlement of one event, with a line that differs from the market statement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demand-response-settlement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Three tabs] --> A[Minimal API]
  A --> E[Eligibility checks]
  A --> S[Store]
  A --> M[SimulatedMarket]
  S --> D[(PostgreSQL)]
  S --> C[Calculator: baseline and money]
  F[Meter CSV] --> V[MeterCsv: accept or refuse the file]
  V --> D
```

`Domain.cs` holds the rules and the calculation as plain functions. `Store.cs` reads and writes the data.

## Stack

| Layer | Choice |
|---|---|
| Server | C#, .NET 8, ASP.NET Core minimal API |
| Database | PostgreSQL through Npgsql, with SQL written by hand |
| Screen | JavaScript and one page |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK and Docker for the database. Run from this folder, then open http://localhost:8080.

```sh
docker run -d --name desk-db -e POSTGRES_PASSWORD=desk -p 5432:5432 postgres:15
export DATABASE_URL=postgres://postgres:desk@localhost:5432/postgres
dotnet test tests/SettlementDesk.Tests
dotnet run --project src/SettlementDesk.Api
```

Give the database a few seconds before the third line. The `Dockerfile` builds one image that brings its own PostgreSQL.

## Technical details

- **Privacy:** no accounts and no personal data. The app calls only its database.
- **Limits:** visitors share the data, and a restart restores the sample. There is one past event and one day to declare.
- **Calculation:** the four highest of the last five weekdays without an event form the baseline. The payment is energy plus capacity, less a penalty for shortfall.
- **Meter files:** a file with one bad line is refused as a whole, with the line number.
- **Tests:** 9 tests cover the baseline, money, eligibility and file rules, and the API on a real PostgreSQL.
- **Not included:** sign-in, a real market or utility connection, scheduled imports, editing an outage.
