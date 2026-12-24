# Claims

Run on 24 December 2026 against `dotnet run --project src/SprintPlanner.Api`, with Chromium for the page and curl for the API.

- "**The forecast comes from the work plan.**" | src/SprintPlanner.Api/Planner.cs:107 | planned, then moved PAY-101 to the other engineer: bank and foreign exchange went from "On time" to "Late by 1 sprint" with no date typed. Break attempt: set the first Screening engineer to 6 days, result "No date: SCR-201 fits nobody"
- "**An item is planned after the item it needs.**" | src/SprintPlanner.Api/Planner.cs:28 | `dotnet test tests/SprintPlanner.Tests`: A_dependency_is_never_planned_before_what_it_needs passes. By hand an item can be ticked without its dependency, and the README says so
- "**Overload is reported, not refused.**" | src/SprintPlanner.Api/Planner.cs:69 | delegated PAY-101 by hand: saved, problem list shows 10 points and room for 7, two objectives late
- "**Work stays inside its team.**" | src/SprintPlanner.Api/Program.cs:55 | PATCH /api/items/SCR-201 with a Payment services engineer: 400 "SCR-201 can only be delegated inside Screening"
- "Capacity is still a plain rule, 0.8 points per day available." | src/SprintPlanner.Api/Planner.cs:11 | read the rule: days times 8, divided by 10, rounded down. 9 days gave room for 7
- "a fixed sample of 14 items, 6 engineers and 4 objectives." | src/SprintPlanner.Api/Seed.cs:22 | counted in GET /api/board

## Not run

- Every step on the live address https://partner-integration-sprint-planner-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
