# Claims

- "The assistant proposes and a person approves." | src/GaDesk.Api/Tools.cs:39 | local: agent reply "Waiting for a person to approve; nothing was written"; live: approve changed WO-1003 to Done
- "Permission is checked before a tool runs." | src/GaDesk.Api/Tools.cs:39 | local: MCP run_report as ben returned "lacks report.run; the tool was not run"
- "The release gate runs the evaluation cases itself." | src/GaDesk.Api/Program.cs:66 | live: 10 of 10, gate ready after three sign-offs as Ana
- "The plan ends 2027-01-26, after the target." | src/GaDesk.Api/Release.cs:31 | live and local slip T8:10 gave 2027-01-26
- "**State:** shared by all visitors and lost on restart." | src/GaDesk.Api/Program.cs:6 | read: one Store per process

## Not run

- Nothing in Try it or Run it was left unrun. Tests ran with a throwaway PostgreSQL: 21 passed.

## Pictures

- pending

## Unsure

- none
