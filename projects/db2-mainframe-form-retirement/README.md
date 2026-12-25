# DB2 Mainframe Form Retirement

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://db2-mainframe-form-retirement-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core on .NET 8](https://img.shields.io/badge/ASP.NET_Core-.NET_8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An agency wants to switch off its mainframe voucher system. First someone must show that the
data arrived intact, that the queries can move, and that the new form writes what the old
screen wrote. This app puts those three checks on one page.

**Live demo: [db2-mainframe-form-retirement-demo.tanglement.dev](https://db2-mainframe-form-retirement-demo.tanglement.dev)**

All vendors, tax IDs and vouchers are invented. No mainframe is connected.

![The readiness page with the data check blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/db2-mainframe-form-retirement/docs/main.webp)

## Try it

1. Start the app as shown under Run it, and press **Reset sample data**. The page says "Not yet", and the first card, for migrated data, is blocked.
2. Open **Data check**. It lists 8 differences, such as a credit loaded as a charge and a row that is missing. Press **Reload with corrected mapping** and the list is empty.
3. Open **DB2 queries** and press **Convert to T-SQL**. `FETCH FIRST 20 ROWS ONLY` becomes TOP (20), and one item is left under **Needs a developer**.
4. Open **Voucher form** and press **Save voucher**. Then press **Approve** as the clerk. It is refused.
5. Choose the supervisor in **Approve as** and press **Approve**. Open **Audit trail** to see the save, the refusal and the approval.

## Screens

| Screen | What it does |
|---|---|
| Readiness | One card for each check, and the items a developer must settle |
| Data check | Compares the mainframe records with the new copy, with a likely cause for each difference |
| DB2 queries | Rewrites a query for SQL Server and lists some of what a developer must settle |
| Voucher form | The old screen beside the new form, with the record each one writes |
| Audit trail | The latest saves, approvals, refusals and reloads |

## Why it is built this way

- **Four fields are compared, not only the totals.** Amount, fund, vendor and paid date are checked on each voucher. A lost leading zero leaves the total the same but still shows up here. Tax ID, service date and status are not compared, so a fault there would be missed.
- **The converter lists some of what needs a person.** Reads of uncommitted data and speed hints are named for a developer. It is a set of text rules, not a SQL parser. It does not flag a `MERGE`. It does not flag a month taken off `CURRENT DATE` either: it rewrites half of it, and the result is not valid T-SQL.
- **The new form writes the old record.** Three captured entries give the same 83 characters as the mainframe wrote. Three samples do not cover each edit rule of the old screen.
- **The person who enters a voucher does not approve it.** The clerk is refused, and so is a supervisor on their own entry. The user is picked from a list, so this shows the rule and is not security.

![The voucher form with a refused approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/db2-mainframe-form-retirement/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> C[MVC controller]
  C --> D[Desk: load, compare, enter, approve]
  C --> Q[Query converter]
  U[Sample mainframe records] --> R[Fixed-width record reader and writer]
  R --> D
  D --> S[(SQLite in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, ASP.NET Core MVC on .NET 8 |
| Data | SQLite in memory, standing in for SQL Server |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/db2-mainframe-form-retirement
dotnet test tests/CutoverDesk.Tests
dotnet run --project src/CutoverDesk
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Privacy:** tax IDs are masked on saved vouchers and in the audit trail. The entry form shows the full number, and opens with an invented one filled in. Anyone who can open the app sees the same data.
- **Mainframe side:** there is no DB2 server. The records are written and read back in a fixed-width layout, with the sign held in the last character of the amount.
- **SQL Server side:** the converted queries and the connection string are text only. They have not been run on SQL Server.
- **First load:** its faults are planted in the code, so the check has something to find.
- **Verdict:** the readiness page still says "Not yet" after the data is fixed, because two query items wait for a developer. There is no button to settle them.
- **Limits:** the form takes amounts up to 999,999,999.99 and stops at 200 vouchers. The audit table keeps the last 500 entries, and the page shows 50.
- **Data:** kept in memory and lost on restart.
- **Tests:** they cover the record layout, both loads, the converter, the connection string, the replayed entries, approval and the pages.
- **Not included:** sign-in, a real mainframe link, and the batch job that reads the records.
