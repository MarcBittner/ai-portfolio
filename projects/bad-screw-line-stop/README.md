# One screw is not right. Does the line stop?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bad-screw-line-stop-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 10](https://img.shields.io/badge/.NET-10-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Somebody has to decide what a worker may do when a tool says a screw is not right. Choose one of
three ways, see the cost.

**Live demo: [bad-screw-line-stop-demo.tanglement.dev](https://bad-screw-line-stop-demo.tanglement.dev)**

Made-up factory, people and readings. Nothing is connected to a real machine. The [user story](docs/story.md) has the acceptance checks.

![The line stopped at station 3, with the cost for 240 other units](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bad-screw-line-stop/docs/screenshot.png)

## Try it

1. Leave **Stop at once and call the supervisor.** chosen and press **Record this reading**. Station 3 closes and two units wait. For the 240: 0 bad screws through, 157 stops nobody needed, 24 h standing.
2. Press **Release as the supervisor**. A new screw reads within limits and the unit moves to station 4.
3. Choose **Try once more with the same screw.** and press **Record this reading**. The unit goes on with 47 degrees in all. For the 240: 33, 82, 16.4 h.
4. Choose **Put in a new screw, then try once more.** and press again: 13, 10, 14 h.
5. Open **All three ways, cause by cause**.

## What it does

One screen: a reading, three ways to answer it (each a row of data with a version), five stations, the counts for 240 units, and the record of unit 0412 with CSV.

## Why it is built this way

- **The second try is judged on the whole turn.** A tight screw reaches its tightness again at once. So `Formula.cs` adds up the turns of the same screw.

```csharp
var turn = newScrew ? reading.Turn.Value : turnBefore + reading.Turn.Value;
```

- **Nothing passes an open hold.** A step is one statement that writes only if no hold is open at that moment (`step-done.sql`). Write transactions take the write lock at once.

```sql
AND NOT EXISTS (SELECT 1 FROM record AS h
     WHERE h.unit = $unit AND h.station <= $station AND h.kind = 'hold'
       AND NOT EXISTS (SELECT 1 FROM record AS r WHERE r.kind = 'release' AND r.hold_id = h.id))
```

- **Reading and hold are written together or not at all.** One press writes once, lines cannot be changed, and the worker cannot release the stop.
- **The hold is tried, not assumed.** At start, 300 orders of presses run on separate connections: units past an open hold, lines written twice and units stuck after release were each 0. Without the condition, a test sees units get through.
- **The 240 are a model.** Six causes, 40 each, with hidden truth the formula never reads. Its numbers stand in `Model.cs`, chosen once; the page uses a second seed. In this model a new screw beats the same screw on all three totals, but not for a worn thread (3 through against 0). Stopping at once lets nothing through and stops the most.

![Three ways by six causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bad-screw-line-stop/docs/detail.png)

## Who runs it this way

- [14 CFR 21.137](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-C/part-21/subpart-G/section-21.137), a United States rule for makers of aircraft parts, asks for procedures to identify, set aside and decide on bad products, by authorized people only, and for records. Our pump borrows that order of steps and claims no compliance.
- A tool maker explains [why two readings](https://www.atlascopco.com/en-us/itba/expert-hub/articles/torque-and-angle), its [rehit check](https://picontent.atlascopco.com/cont/external/dir/5f/28965699467__html5_external/en-US/28965685387.html) and [its crossed thread limits](https://picontent.atlascopco.com/cont/external/short/html/ToolsTalk-2-2-18/en-US/13042793099.html). Here a finished reading is judged.
- [ISA-95](https://www.isa.org/standards-and-publications/isa-standards/isa-95-standard) places such systems between the machines and the business system. Another maker's system [blocks stock for a quality order](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/quality-orders).

Pages noted on 1 January 2027, not reopened during the build. None says how many tries a worker should have: the three ways are our own question, and the limits are made up.

## Architecture

```mermaid
flowchart LR
  B[Page: HTML, CSS, JavaScript] --> A[ASP.NET Core minimal API]
  A --> F[Formula.cs]
  A --> S[Store.cs and .sql files]
  S --> D[(SQLite in memory, one per visitor)]
  A --> T[Trial.cs: 240 made-up units]
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, .NET 10 (supported [until November 2028](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)) |
| Data | SQL by hand, SQLite through Microsoft.Data.Sqlite |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | xUnit |

Built in the three languages such a project is written in: SQL, C# and JavaScript. It does not use or connect to any commercial manufacturing system. No AI model: a rule people can read decides a stop.

## Run it

Needs the .NET 10 SDK.

```bash
cd projects/bad-screw-line-stop
dotnet test tests/LineStop.Tests
dotnet run --project src/LineStop   # http://localhost:8080
```

## Technical details

- **Privacy:** a cookie keys your own database in memory; at most 200 are kept.
- **Limits:** the model is invented. A bad screw whose first reading looks good is found by none of the three ways. No tool is connected. One line and one step only.
- **Assumptions:** a stop is 6 minutes, a second try 12 seconds, a new screw 90.
- **Left out:** editor, search, charts, sign-in, machine links, to keep one job.
- **Main choice:** the hold is checked inside the writing statement, not read first and written later.
- **At ten times the size:** one server database. In SQL Server the same check would need a transaction with `UPDLOCK` and `HOLDLOCK` hints. A plan; it has not run.
- **People's data:** none here; in a plant, who did what is staff data with access and retention rules.
