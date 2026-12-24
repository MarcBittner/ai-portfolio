# Claims

Run on 24 December 2026 against `dotnet run --project src/Planner` with a real MariaDB, with Chromium for the page and curl for the API.

- "**The dates come from past speed.**" | src/Planner/Domain/Forecaster.cs:14 | `dotnet test tests/Planner.Tests`: Velocity_uses_median_and_second_worst_of_six_sprints and Status_compares_normal_and_slow_pace_with_the_target pass
- "**New people do not count in full on day one.**" | src/Planner/Domain/Forecaster.cs:34 | A_new_hire_ramps_and_a_moved_engineer_starts_at_half_speed passes. Break attempt: a hire in sprint 3 was refused with "A new hire can start in sprint 4 to 12."
- "**Each option is worked out by running the plan again.**" | src/Planner/Domain/Planning.cs:78 | applied the Integrations hire: the item changed to "At risk", and the counts matched the option
- "**The report uses the same forecast as the screen.**" | src/Planner/Domain/StatusReport.cs:14 | saved a report, deferred an item, and the draft listed the two changed statuses that the table showed
- "The item **Two-way ERP sync for purchase orders** is due Apr 9, 2027 and forecast for May 7, 2027, held up by Integrations." | src/Planner/Domain/Forecaster.cs:11 | read in the page and in GET /api/board after a reset
- "**Known fault:** while an item is late or at risk, a sixth open hire gives a server error." | src/Planner/Domain/Planning.cs:28 | posted six hires for each of the five streams: five answered 200, the sixth 500, then GET /api/board answered 500. On the page: "The server answered 500." Odd input: with all seven items deferred, the sixth hire answered 200
- "Cancelling a hire or **Reset sample data** clears it." | web/src/main.tsx:122 | in Chromium, on the page still open after the error: cancelling one hire cleared the message, and so did the reset button in a second try
- "If you reload first, the page has no buttons." | web/src/main.tsx:31 | reloaded after the sixth hire: the text was "The server answered 500." and the page had 0 buttons
- "Late promised items come first, then other late ones, then those at risk" | src/Planner/Domain/Planning.cs:57 | after a reset, row 2 is at risk, but the options are for row 4, which is promised and late. 720 random plans through the API: the pick followed this order each time, 33 of them with an at risk item above the late one
- "Five hires work." | src/Planner/Domain/Planning.cs:28 | the first five of those posts answered 200 with a full board
- "ten engineers, seven roadmap items and two-week sprints from January 2027." | src/Planner/Data/schema.sql:14 | counted in GET /api/board after a reset

## Not run

- Every step on the live address https://roadmap-velocity-hiring-planner.demo.tanglement.ai: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
