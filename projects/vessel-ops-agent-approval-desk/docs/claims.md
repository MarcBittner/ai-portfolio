# Claims

- "The agent proposes, a person approves." | src/VesselDesk.Api/Store.cs:100 | local: Complete WO-1003 then Approve as ana changed the job
- "Permission is checked where tools run." | src/VesselDesk.Api/Tools.cs:31 | local: Ben denied; read Mcp.cs
- "The planner is rules." | src/VesselDesk.Api/Agent.cs:30 | read; dotnet test passed
- "The release gate runs the evaluation cases." | src/VesselDesk.Api/Release.cs:80 | local API: slip T8 by 10
- "It stays closed if the evaluation pass rate is under 90 percent or the plan ends after the target." | src/VesselDesk.Api/Release.cs:80 | read
- "In the release board choose ticket T8, enter 10 business days and press **Recalculate**." | src/VesselDesk.Api/Release.cs:28 | local API /api/release?slip=T8:10
- "xUnit, plus ten evaluation cases" | src/VesselDesk.Api/Evals.cs:9 | dotnet test passed; page showed 10 of 10

## Not run

- Step 4 was run through `/api/release?slip=T8:10`, not by typing in the page.
- There is no live address; the steps were run on a local server.

## Pictures

pending

## Unsure

none
