# Capital call allocation, old calculation against new

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-allocation-parity.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)](https://learn.microsoft.com/aspnet/core/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A private markets fund asks its investors for money in "capital calls". Moving that
calculation from an old desktop program to a new service can change amounts without anyone
noticing. This app runs both ways of calculating side by side, splits each changed line total by cause, and holds back posting until each cause has a written decision.

**Live demo: [fund-allocation-parity.demo.tanglement.ai](https://fund-allocation-parity.demo.tanglement.ai)**

The fund, the investors and the figures are invented.

![The capital call screen with the trace of one amount](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-allocation-parity/docs/main.webp)

## Try it

Visitors share one workspace, so start with **Reset sample data**.

1. On **Capital call**, the Q2 2026 call is selected. Click the **Investment** amount for Northfield Teachers Pension. The trace shows the formula, the value before rounding and the penny adjustment.
2. Open **Old vs new**. Under Excused investors, type a reason of at least 10 characters and press **Keep desktop behaviour**. The blocker list says the Q2 2026 call does not reconcile: 3,648,648.65 short.
3. Under each of the three causes, type a reason and press **Adopt new behaviour**. The banner changes to say the new service is cleared.
4. Open **Capital call** and press **Post this call**. The button changes to **Posted**.
5. Open **Posted runs**. Press **Correct commitment** (Okafor Family Office and 20000000 are filled in), then **Replay**. The posted lines match to the cent, and the lines that would differ today are listed. Press **Try to overwrite** and the database refuses.

## Screens

| Screen | What it does |
|---|---|
| Capital call | Splits one call into management fee, investment and expenses per investor, with a trace for a clicked amount |
| Old vs new | Three causes of difference, a decision box for each, the blockers, and the difference per investor |
| Posted runs | Change a commitment, replay a posted run, try to overwrite it |

## Why it is built this way

- **Changed line totals are split by cause.** The code turns on one behaviour at a time, in a fixed order, so the parts add up to the whole difference. A different order could give different parts. A line is listed only when a cause changes its total, so money moving between its parts alone does not show.
- **Posting waits for decisions.** The server refuses to post until the three causes each have a written reason and the calls reconcile. Keeping old behaviour is allowed, but not when it leaves a call short or over. The app does not judge what the reason says.
- **Leftover cents are placed by rule.** Money is `decimal`. With the new rounding, shares are rounded down and the leftover cents go to the largest remainders, so the same inputs give the same lines. Keeping the old rounding switches this off.
- **A posted run can be replayed.** It stores its own fund data and rules, not only the amounts, so a later commitment change does not alter the replay.
- **The database refuses updates and deletes of posted runs.** Triggers do this. They do not cover every way of writing to the file, such as replacing a row. **Reset sample data** still removes the whole database file, so this demo is not a permanent record.

![The old and new calculations compared, with a decision recorded for a cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-allocation-parity/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screens] -->|JSON| A[ASP.NET Core API]
  A --> D[Desk: fund data and decisions in memory]
  D --> E[Engine: one calculation, three switches]
  D --> P[Parity: compare and gate]
  P --> E
  D --> S[(SQLite posted runs)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C#, ASP.NET Core minimal API |
| Store | SQLite through `Microsoft.Data.Sqlite` |
| Screens | React 18, TypeScript, Vite |
| Tests | xUnit for the calculation, gate and API; Vitest for amount formatting |

## Run it

Needs the .NET 8 SDK and Node.js.

```bash
cd projects/fund-allocation-parity
dotnet test tests/FundAllocation.Tests
cd web && npm ci && npm test && npm run build -- --outDir ../src/FundAllocation.Api/wwwroot && cd ..
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/FundAllocation.Api
```

Then open `http://localhost:8080`. A `Dockerfile` builds the same app as one image.

## Technical details

- **The old side:** it is the same calculation with the three switches off (`Engine.cs`), not a real desktop program.
- **Data:** seven investors and three calls, written in `Sample.cs`.
- **State:** fund data and decisions live in memory. A restart or a reset starts over.
- **Hashes:** each posted run is hashed with the previous run's hash, or a fixed word for the first. Replay checks that one record's stored inputs against its hash. It does not walk the whole chain, and the hash does not cover the stored total.
- **Privacy:** there is no sign-in, and what one visitor decides the others see.
- **Commitment changes:** accepted from 1,000,000 to 500,000,000.
- **Not included:** fund waterfalls, equalisation, currencies, or a separate calculation service.
