# Claims

- "The checks are code, not a model." | src/ReleaseGate/Gate.cs:13 | reviewed the samples in Chromium; no model call in the code
- "The same manifest and target give the same findings, and each comes from a named rule in the code." | src/ReleaseGate/Gate.cs:16 | read Run(): every finding is added with a rule id
- "You can break a release yourself." | src/ReleaseGate/wwwroot/app.js:93 | added a use of account.zz in the manifest and reviewed: one more blocker
- "The server keeps no release." | src/ReleaseGate/Program.cs:31 | reloaded the page: back to 7 blockers
- "Access follows privilege depth." | src/ReleaseGate/Access.cs:52 | set Action to Write as the technician: one record allowed
- "For a missing column on a table that only the target has, the next review stops with an error." | src/ReleaseGate/Gate.cs:131 | pressed Apply fix on account.zz: "The manifest has a missing or duplicated field."
- "Tests: 13 xUnit test cases cover the three samples, their fixes, privilege depth and the API." | tests/ReleaseGate.Tests/GateTests.cs:15 | dotnet test: 13 passed
- "Needs the .NET 8 SDK." | src/ReleaseGate/ReleaseGate.csproj:3 | built and tested with SDK 8.0
- "The page is then at http://localhost:8080, unless PORT is set." | src/ReleaseGate/Program.cs:6 | ran with PORT=8761
- "Request size: the server takes request bodies up to 64 KiB." | src/ReleaseGate/Program.cs:5 | read the limit

## Not run

- The live address is refused by this session's network. The Try it steps were clicked through with Playwright on a local copy.
- `dotnet run` was run with PORT=8761.
- The Docker build was not run.

## Pictures

Pending.

## Unsure

Nothing.
