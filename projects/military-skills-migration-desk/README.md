# Military Skills Migration Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://military-skills-migration-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)
![Java](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-8-512BD4?logo=dotnet&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-20-DD0031?logo=angular&logoColor=white)

An application that turns military training into civilian credentials is moving from Java to
.NET and Angular. A service member should get the same answer before and after. This app runs
both over the same sample records, lists the ones that differ and names the porting mistake.

**Live demo: [military-skills-migration-desk.demo.tanglement.ai](https://military-skills-migration-desk.demo.tanglement.ai)**

All people, hour requirements and records are invented.

![The regression run listing records where the .NET code differs from the Java code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/military-skills-migration-desk/docs/main.webp)

## Try it

1. On **1 Regression run**, read the headline: 39 of the 40 records differ from the Java application.
2. Tick **Count the boundary day**, then **Truncate credit hours per course**. The count stays at 39 after the first and drops to 3 after the second.
3. Tick **Ignore case in occupation codes**. The headline says that all 40 records match.
4. Press **Reset to first port**, then press record SM-104 in the table. The old Java page and the new Angular view of that person appear.
5. Press **4 SQL tuning** to read the report query before and after, with the logical reads of each.

## Screens

| Screen | What it does |
|---|---|
| 1 Regression run | The count of differing records, three fixes to switch on, and the differences with the causes found |
| 2 Old and new screen | One service record, as the Java page and as the Angular view |
| 3 Components | What moved and what it depends on |
| 4 SQL tuning | The report query before and after, the two indexes and recorded logical reads |

## Why it is built this way

- **The old code is the reference.** The .NET app sends the records to the running Java program and compares the five fields of each answer. The limit: this Java program is a small stand-in written for the demo.
- **A difference names its cause.** The run switches on each unticked fix by itself and lists the ones that change the .NET answer. The limit: the causes come from these three fixes only, and one fault can hide another.
- **A faster query has to return the same rows.** A test compares both result lists on SQL Server and asks for less than half the logical reads. The limit: it runs when a SQL Server is configured, on seeded data and one report date.

![One service record shown by the old Java page and the new view](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/military-skills-migration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> A[ASP.NET Core app]
  A --> P[C# port of the rules]
  A -->|local HTTP| J[Java program with the old rules]
  T[Tests] --> S[(SQL Server)]
```

## Stack

| Layer | Choice |
|---|---|
| Old application | Java, using the built-in HTTP server |
| New API | C# on ASP.NET Core |
| Screen | Angular and TypeScript |
| Query tuning | T-SQL on SQL Server |
| Tests | xUnit and a Java rule check |

## Run it

Needs Java 21, the .NET 8 SDK and Node. Run these from `projects/military-skills-migration-desk`, then open http://localhost:8080.

```bash
javac -d out legacy/src/legacy/Rules.java legacy/src/legacy/LegacyServer.java
java -cp out legacy.LegacyServer 8081 &
cd web && npm ci && npm run build && cd ..
cd src/Migration.Api
LEGACY_URL=http://127.0.0.1:8081 dotnet run --urls http://localhost:8080 --webroot ../../web/dist/web/browser
```

To test, leave the Java program running and, from the project folder:

```bash
LEGACY_URL=http://127.0.0.1:8081 dotnet test tests/Migration.Tests
```

## Technical details

- **Rules:** four occupation code prefixes each lead to a credential. Courses older than five years on 1 December 2026 are left out.
- **One container:** the .NET app starts the Java program and calls it over the loopback address.
- **SQL:** the seed has 20,000 members and 800,000 courses. The page shows figures recorded from a run; the app does not connect to a database.
- **Tests:** with `LEGACY_URL` unset the comparison against Java returns early and counts as passed. The query test does the same unless `MIGRATION_SQL` names a SQL Server.
- **Not included:** a real JSP container, sign-in and saved changes.
