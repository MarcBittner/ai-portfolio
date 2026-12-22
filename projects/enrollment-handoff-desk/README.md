# enrollment-handoff-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://enrollment-handoff-desk-demo.tanglement.dev

![six admitted students blocked before term start, grouped by cause](docs/screenshot.png)

A student admitted to an online college has to pass from the admissions CRM to the student system, to course registration and to the learning platform. When one handoff fails, the student cannot start class and often nobody notices until the term begins. This desk shows who is blocked and why, repairs and replays the handoff without creating duplicates, and records what to change. All students, records and errors are invented.

## Try it

1. Press **Reset sample data**. The red banner reads **6** admitted students cannot enter class yet.
2. Click the name **Priya Raman**. The log under the table shows the student system rejecting program code `MED-CI-27`.
3. On the card **New program code has no match**, press **Replay 3 students**. All three stay blocked and the message says to apply the fix first.
4. Press **Add mapping MED-CI-27 to CURR-INSTR**, then **Replay 3 students** again. The banner drops to **3**. Press **Replay this student** under Priya's log: 0 records are written.
5. Press **Draft advisor update with AI**. Then type a reason under **Reason for the choice**, press **Record decision** and read the post-incident review.

## Why it is built this way

- Each student and step is a primary key, and one stored procedure writes it. Replaying twice, or two people replaying at once, cannot register a student twice.
- A replay before the fix fails again and counts the attempt, so a data fault is not mistaken for a passing outage.
- The advisor note is checked in code: every blocked student is named and nothing is called solved. A draft that fails the check is replaced by a plain template, and the screen says which one you are reading.
- The review records the option chosen, its reason and the risk accepted, so the trade-off can be read later by people who were not there.

## Technical details

- C# and ASP.NET Core 8 minimal API. Angular 20 and TypeScript front end.
- SQL Server: [`schema.sql`](src/HandoffDesk.Api/Sql/schema.sql) has the tables, indexes and `dbo.usp_complete_step`; [`SqlStore.cs`](src/HandoffDesk.Api/SqlStore.cs) uses them when `HANDOFF_SQL` holds a connection string.
- What runs where: the live page keeps its data in memory, shared by all visitors, and resets on restart. The tests run the same store checks in memory and against SQL Server 2022.
- Tests (xUnit): replay before and after a fix, no duplicates under parallel replays, the draft check, API input rejection.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: real Dynamics 365 or Campus Nexus connections (both are simulated), sign-in, Azure deployment.

```sh
docker build -t enrollment-handoff-desk . && docker run -p 8080:8080 enrollment-handoff-desk
```
