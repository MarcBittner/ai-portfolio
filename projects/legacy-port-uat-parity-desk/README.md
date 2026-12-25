# Legacy Port Parity Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legacy-port-uat-parity-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927)

When a benefit calculator moves from an old desktop form to a web app, claimants must be paid
the same as before. This app runs invented claims through the old rules and the new code,
shows where the pay differs, and groups the differences into defects to fix.

**Live demo: [legacy-port-uat-parity-desk.demo.tanglement.ai](https://legacy-port-uat-parity-desk.demo.tanglement.ai)**

All claims are invented. The project holds no desktop form: the old form's rules are written again in C#.

![Old and new calculations side by side, with five claims that pay differently](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-port-uat-parity-desk/docs/main.webp)

## Try it

1. Open the address. The first tab, **Start here: system map**, shows where each of the three rules lives.
2. Press **1 Requirements**. Under rule R2, type a question in the box and press **Add note**. The note appears on the rule.
3. Press **2 Legacy vs port**. It shows 5 differ of 10 claims, and the last column names the likely rule.
4. Press **3 UAT triage**. Press **Apply fix and re-run** on UAT-2. Four claims still differ. Apply the other two fixes to reach "all claims match". **Reset the walk-through** brings the faults back.
5. Press **4 SQL Server objects** to read four T-SQL files.

## Screens

| Screen | What it does |
|---|---|
| Start here: system map | What the system is for, where each rule lives, and the tables of the app's own database |
| 1 Requirements | Three rules, each with a worked example and room for notes |
| 2 Legacy vs port | Ten claims with reduction, recovery and pay from both calculations |
| 3 UAT triage | One defect per rule with severity, money at risk, a fix button and an audit trail |
| 4 SQL Server objects | The T-SQL for the tables, function, stored procedures and nightly job |

## Why it is built this way

- **Each claim is calculated twice.** The legacy class and the ported class take the same claim and rule values, and the two results are compared field by field. The limit: a fault that none of the ten claims reaches goes unseen.
- **The likely rule is found by trying fixes one at a time.** A rule is named when switching on its fix changes the new result for that claim. The limit: it knows only the three faults built into the port.
- **Fixes and notes are kept per browser.** The page sends an id with each call. The limit: calls with no id, or a badly formed one, share one anonymous state, and a long log or a restart drops entries.
- **The T-SQL holds the same rules as a function.** A test compares it with the C# legacy class for each claim. The limit: that test is skipped unless `PARITY_SQL` points to a SQL Server.

The faults planted in the port are rounding half to even, a waiver lost once a claim reaches the week limit, and a recovery cap taken on the gross benefit.

![Three defects with severity, money at risk and a fix button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-port-uat-parity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[ASP.NET Core API]
  A --> L[Legacy rules in C#]
  A --> P[Ported rules in C#]
  A --> M[(SQLite in memory)]
  A -->|shows as text| F[T-SQL files]
  T[xUnit tests] -->|run when PARITY_SQL is set| S[(SQL Server)]
  F --> S
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, ASP.NET Core minimal API |
| Screen | React served as static files, no build step |
| Live data | SQLite in memory: rule values and the audit trail |
| Database objects | T-SQL for SQL Server |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Run these from `projects/legacy-port-uat-parity-desk`, then open http://localhost:8080.

```bash
dotnet test tests/ParityDesk.Tests
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/ParityDesk.Api
```

To run the SQL Server tests too, set `PARITY_SQL` to a connection string for a throwaway SQL Server first.

## Technical details

- **What runs where:** the live page calculates in C# and keeps rule values and the audit log in SQLite. It shows the T-SQL files and does not run them.
- **T-SQL:** tables with keys, check constraints and a filtered index, the function `dbo.fn_ClaimOutcome`, the procedures `dbo.usp_RefreshExpectedOutcomes` and `dbo.usp_RunParity`, and a SQL Server Agent job. `usp_RunParity` takes the rows that `/api/parity` returns, as JSON.
- **Severity:** high when the money at risk is 100 or more. Otherwise medium when it is 1 or more, or when more than one claim is hit. Otherwise low.
- **Money at risk:** the pay differences, ignoring sign, added up over the claims that point to that rule before any fix.
- **Notes:** an empty note or an overlong one is refused. Old log entries are trimmed when new ones are added.
- **Privacy:** there is no sign-in. Do not type real claimant details into a note.
- **Tests:** xUnit tests cover the rules, the API and the SQL Server objects. `ci.sh` starts a SQL Server 2022 container for the SQL ones.
- **Not included:** a real desktop client, PDF forms, sign-in.
