# Release planning board for a filing software team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://filing-release-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![Angular](https://img.shields.io/badge/Angular-DD0031)
![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927)

A manager of a team that builds state filing software has to say what fits in the next release,
what does not and why, and whether it is safe to ship. This board plans the work against
developer and testing days and shows what still blocks the release.

**Live demo: [filing-release-board.demo.tanglement.ai](https://filing-release-board.demo.tanglement.ai)**

The teams, people and work are invented. Visitors share one set of data.

![Capacity and the items planned into the release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/filing-release-board/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Go**. It is refused, and the list under **Blockers** shows unreviewed work, untested work and two serious defects.
2. Set **Acting as** to Developer. Press **Fix** D-41 and **Fix** D-42, then **Record review** on F-102.
3. Set **Acting as** to QA lead and press **Pass QA** on F-101 and F-102. **Blockers** now reads "Nothing blocks this release".
4. Set **Acting as** to Senior manager, type a **Decision note** and press **Go**. The call is recorded with its time.
5. Press **Vendor delivered** on F-105. F-105 joins the release, F-108 drops out because testing days are full, and the recorded go is cleared.

## What it does

| Part | What it does |
|---|---|
| Capacity | Planned days against available days for each developer and for testing |
| In this release | Planned items with owner, stage, open defects, next step and priority arrows |
| Deferred items | Items left out, the reason and, for some, a button that clears that reason |
| Release go / no-go | Blockers, one person risks, the rollback plan and the recorded call |

**Team** switches between two teams, each with its own work.

## Why it is built this way

- **Testing days are a limit of their own.** An item that fits developer time but not testing time is left out. Items are taken in priority order, and each goes to one developer with the skill.
- **An item left out carries a reason.** It can be unagreed criteria, a vendor, a needed item that is not planned above it, testing time or developer time. Only the first that applies is shown.
- **A go is refused while a blocker stands.** Blockers are planned items without review or testing, open serious defects on them and a missing rollback plan. Risks and deferred items do not block.
- **A change to the plan clears the recorded call.** Editing capacity, items, defects or order through the board removes it.
- **SQL Server separates the teams' rows.** With SQL Server, a row level security policy limits a connection to one team. The team comes from the request address and there is no sign-in. The live demo keeps its data in memory instead.

![The blockers list beside the decision controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/filing-release-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Angular page] --> A[ASP.NET Core API]
  A --> C[Role rules for changes]
  C --> P[Planner and release check]
  A --> S[(Store: memory or SQL Server)]
```

## Stack

| Layer | Choice |
|---|---|
| API | C# on ASP.NET Core minimal API |
| Web | Angular and TypeScript |
| Store | In memory, or SQL Server with row level security |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK and Node 22.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/filing-release-board/web
npm ci
npm run build
cd ..
dotnet test tests/ReleaseBoard.Tests
dotnet run --project src/ReleaseBoard.Api -- --webroot ../../web/dist/web/browser
```

Then open http://localhost:5000.

## Technical details

**Data.** Two teams with developers, items in priority order, defects and the people who know each area. An area known by one person is listed as a risk when the release changes it.

**Roles.** The server checks what the chosen role may change. A QA pass also needs a code review and no open high or critical defect on the item. Reset and reading need no role.

**Limits.** Days per developer are 0 to 60, testing days 0 to 200, and notes and the rollback plan up to 300 characters.

**Storage.** Set the environment variable ConnectionStrings__Sql to use SQL Server; the schema and policy are created when the app first uses the database. Without it a restart clears the data.

**Privacy and safety.** Anyone can act as any role, so this is not access control. Do not enter real names.

**Not included.** Sign-in, schema migrations, links to an issue tracker and more than two teams.
