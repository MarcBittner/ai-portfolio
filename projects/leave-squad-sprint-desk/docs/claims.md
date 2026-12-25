# Claims

- "The forecast is plain arithmetic." | src/SquadDesk.Api/Planner.cs:26 | live: 17, then 15, then 13 of 28
- "Each engineer has four days left times their points per day." | src/SquadDesk.Api/Domain.cs:13 | read Seed: day 6 of 10; page showed "points of time left"
- "A model draft is checked before it is shown." | src/SquadDesk.Api/Update.cs:44 | dotnet test A_model_draft_is_checked_against_the_board passed; live draft shown as model
- "The headline reads 17 of 28 open points will miss the sprint, with 2 stories blocked." | web/src/headline.ts:14 | live walk
- "The headline drops to 15, and LV-206 is now at risk because Dana does not have time for both stories." | src/SquadDesk.Api/Planner.cs:26 | live walk
- "Luis now has a story for that goal and the headline drops to 13." | src/SquadDesk.Api/Planner.cs:26 | live walk
- "Press **Replay: overwrite the rule** and 3 past decisions would change." | src/SquadDesk.Api/Replay.cs:43 | live walk
- "Runs seven past leave cases against two ways of storing a rule change" | src/SquadDesk.Api/Replay.cs:22 | counted
- "The recorded decisions are computed with the rule in force on each start date." | src/SquadDesk.Api/Replay.cs:43 | read Run
- "The model is optional." | src/SquadDesk.Api/Update.cs:55 | local app without a gateway; dotnet test 10 passed

## Not run

- `docker build`: images are not built on this machine.
- Node 22: the web build and test ran on the machine's own Node.

## Pictures

pending

## Unsure

none
