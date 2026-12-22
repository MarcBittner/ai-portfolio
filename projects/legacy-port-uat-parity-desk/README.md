# Legacy port parity and UAT desk

Live demo: https://legacy-port-uat-parity-desk.demo.tanglement.ai

A large system with a lot of business rules is being moved from a Winforms client to a React front end on a C# Web API. The risk is that a rule changes on the way across. Someone new to the system starts at the system map: what it is for, where each rule lives in the old and new code, and the database tables behind it. The demo then shows three habits that keep the rules intact:

1. **Write the rules down.** Each rule is recovered from the legacy form with a worked example that becomes an acceptance check, and you can add a clarification to take back to the business owner.
2. **Prove the port matches.** The same ten claims run through the legacy calculation and the ported endpoint, side by side. Any claim paid differently is a port defect, with the likely rule named.
3. **Triage acceptance findings.** Each defect groups the failing claims by cause, sized by the money at risk. Applying a fix re-runs all ten claims and the parity table updates.

The three seeded defects are the kind a port really produces: half-cent rounding (.NET rounds to even by default, the old form rounded half up), a waiver that stops working past a week limit, and a recovery cap taken on the wrong base.

## Try it

Open the page and follow the "Try this" box: add a note to rule R2, find the five claims that differ in step 2, then apply the three fixes in step 3 and watch parity return.

## Technical details

- C# ASP.NET Core 8 minimal API (`src/ParityDesk.Api`), React 18 front end served from `wwwroot` (React is vendored, no build step).
- `Core.cs`: `Legacy.Calc` (the old rules) and `Ported.Calc` (the port, with each defect fixed by its own switch), `Spec.Parity` and `Spec.Defects`. A mismatch is attributed to a rule by asking which single fix changes the ported result.
- `Store.cs`: rule parameters and each visitor's audit trail in a SQL table. SQLite in memory stands in for SQL Server here, so the queries are plain ANSI SQL.
- Endpoints: `GET /health`, `/api/map`, `/api/requirements`, `POST /api/requirements/{id}/note`, `GET /api/parity`, `/api/defects`, `POST /api/defects/{id}/resolve`, `POST /api/reset`, `GET /api/log`.
- Each browser gets its own state through an `x-client` header. State lives in memory and entries are dropped after six hours.
- Tests: `dotnet test tests/ParityDesk.Tests` (rule maths, attribution, severity, per-visitor state).
- Not built: Acrobat forms, a real Winforms client, SQL Server.
