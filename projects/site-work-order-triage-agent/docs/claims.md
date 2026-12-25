# Claims

- "A locked-out machine's orders are held, not planned." | src/SiteDesk.Api/Agent.cs:46 | POST /api/agent "everything in zone A" and "zone D" on a local run: orders on A-102 and A-302 only in refused
- "A job waiting on a held job is held too." | src/SiteDesk.Api/Agent.cs:40 | dotnet test (Dependents_of_locked_out_orders_are_held); limit read from the loop order
- "Prerequisites go first." | src/SiteDesk.Api/Scheduler.cs:6 | dotnet test (Scheduler_respects_dependencies_before_priority); "electrical work in zone B" planned WO-1002 without WO-1001
- "Late means past the due time." | src/SiteDesk.Api/Overdue.cs:11 | dotnet test; overdue table on the live address
- "The planner is plain rules." | src/SiteDesk.Api/Agent.cs:18 | "zone D" on a local run planned across all zones
- "Seven tests cover the date bug and its fix, finished orders, dependency order, a cycle, the lockout hold, a held prerequisite and the trade filter." | tests/SiteDesk.Tests/CoreTests.cs:11 | dotnet test: 7 passed
- "A request that is blank or longer than 300 characters gets a 400 reply." | src/SiteDesk.Api/Program.cs:25 | 301 characters on a local run: 400
- "The limit: the site clock is fixed at 2026-03-10 14:00." | src/SiteDesk.Api/Domain.cs:15 | overdue table and trace on the live address show 2026-03-10 14:00

## Not run

- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
