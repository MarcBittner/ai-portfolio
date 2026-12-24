# Drill Make-up Approval Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drill-makeup-approval-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQL Server](https://img.shields.io/badge/SQL_Server-T--SQL-CC2927)](https://learn.microsoft.com/sql/)

Members of a Guard or Reserve unit who miss a drill period (UTA) can make it up as equivalent
training on another day, if the unit approves it in time. This desk checks each request against the unit's rules, and warns the
approver when a yes to one member takes the last possible day of another.

**Live demo: [drill-makeup-approval-desk-demo.tanglement.dev](https://drill-makeup-approval-desk-demo.tanglement.dev)**

The unit, its members, the calendar and the rule values are invented.

![Requests on the left, and the approval that would take another member's last day on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drill-makeup-approval-desk/docs/screenshot.png)

## Try it

1. Press **Try to approve** TSgt. Mara Quill. The desk refuses: the seat on Sat 21 Aug is the last chance for Dale Whitlock.
2. Press **Use** Fri 27 Aug **instead**. The advice turns to **Ready to approve**.
3. Press **Test: two approvers press Approve at once**. Two approvals are sent together. One is saved, and the other is told who was first.
4. Press **Show who has no day left**, then **Add** Sat 4 Sep **as a make-up day**, then **Approve for** Sat 4 Sep. The line above the buttons now says everyone still has a day.
5. Under **Make-up days**, take a seat away from 28 August and watch that line and the advice change. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Requests | Each request with its advice: approve, move, fix the hours, seats short, or no day left |
| Decision | Eight rules with the fact behind each, the nearest day that works, and approve, return or reopen |
| Make-up days | Supervised days and their seats, plus two unit rules you can change |
| Paste your own requests | Reads your lines, or names the lines that are wrong and adds none |
| Log | Decisions, refused attempts and looks at personal data |

## Why it is built this way

- **An approval is checked against the other open requests.** A small flow calculation places open requests on days, earliest deadline first. If approving one request leaves another without a place, the desk says whose. It plans for known requests only, not for those still to come.
- **Two web servers on one database cannot give away one seat twice.** The lock sits in the database, not in the web process: `sp_getapplock` on SQL Server, an immediate transaction on SQLite. The state is read again after the lock is held. It holds for servers that share the database, and decisions wait for each other.
- **A stale page is refused, not merged.** Each request carries a version. A decision made on an old version is turned away with the name of the person who was first.
- **A rule break has no override, a hard choice has one.** An approver can still take someone's last day, but has to write the reason, and it goes in the log.

![One approval saved and one turned away, after the request moved to a day that works for both](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drill-makeup-approval-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, plain JavaScript] --> C[DeskController]
  C --> D[Desk: who may decide, version, log]
  D --> R[RuleBook and Planner]
  D --> S[Store: lock, read, save]
  S --> L[(SQLite, live demo)]
  S --> M[(SQL Server, MAKEUP_SQL set)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# with ASP.NET Core controllers on .NET 8 |
| Page | HTML, CSS and JavaScript without a framework |
| Data | T-SQL tables, constraints and two stored procedures for SQL Server; the same tables in SQLite; Dapper |
| Tests | xUnit, with two web servers on one database |

## Run it

Needs the .NET 8 SDK. The tests skip SQL Server unless `MAKEUP_TEST_SQL` holds a connection string.

```bash
cd projects/drill-makeup-approval-desk
dotnet test tests/MakeupDesk.Tests
PORT=8080 dotnet run --project src/MakeupDesk
```

## Technical details

- **SQL Server:** set `MAKEUP_SQL` to a connection string and the desk creates its tables from `sqlserver.sql`. The live demo runs on SQLite, because SQL Server does not fit in its small container. `ci.sh` runs the desk tests on both, with SQL Server 2022 in a container.
- **Personal data:** ID numbers and absence reasons are left out of the page data. An approver can ask for them, and the look is logged.
- **Tests:** the rules at their limits, the advice for the sample worked out by hand, the placement against an exhaustive search on 400 random boards, and two servers deciding in the same moment.
- **Data:** the day is fixed at 9 August 2027, so the year-end pressure is the same whenever you open it. Each browser gets its own desk of up to 60 requests, in a temporary SQLite file named by a random cookie. The 200 most recent are kept. With `MAKEUP_FILE` or `MAKEUP_SQL` set, everyone shares one desk.
- **Rules:** 90 days and 4 hours are example values. Check the regulation that applies to your unit.
- **Not included:** sign-in (the "Working as" list is a picker), email, pay system links and several units.
