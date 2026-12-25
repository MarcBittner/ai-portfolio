# Claims behind the README

- "Rules are data with a version." | src/Underwriting.Contracts/Rules.cs:93 | read the two rule sets; replay on the live address said rule set version 2 gives the same answer
- "Each decision stores its inputs, data pulls, rule version and result, and a replay runs the rules again and compares." | src/Underwriting.Api/DecisionService.cs:72 | pressed Replay this decision on the live address: match, Declined
- "A failed data pull goes to a person." | src/Underwriting.Contracts/RulesEngine.cs:44 | Credit bureau down, locally and live: under review with a case, the bureau pull failed after 3 attempts
- "The case is referred even if another rule fails." | src/Underwriting.Contracts/RulesEngine.cs:44 | tried to break it with a file that has no score and an amount over the maximum: it declined, which is the stated limit and not a failed pull
- "Doubt about identity blocks an automatic decline." | src/Underwriting.Contracts/RulesEngine.cs:38 | identity mismatch with a very large loan: referred as a data conflict, not declined
- "Overturning a decline takes two reviewer names." | src/Underwriting.Contracts/Review.cs:66 | requester claiming the override case got 409 four_eyes; a second name claimed and approved it
- "The one who asks cannot approve, and only an application the rules declined can be reopened." | src/Underwriting.Api/MemoryStore.cs:142 | a second override got 409 override_exists, a reviewer's own decline could not be overridden
- "The Social Security number field is not kept in full." | src/Underwriting.Api/DecisionService.cs:60 | read the schema and the submit path: last four digits and HMAC-SHA256; a name holding 9000 00001 was accepted, which is the stated limit
- "Tests: 251 pass without a database, on the in-memory store." | tests/Underwriting.Tests/Underwriting.Tests.csproj:1 | dotnet test with UNDERWRITING_SQL unset, SDK 8.0.428: 251 passed
- "Needs Node and a current .NET 8 SDK; version 8.0.134 fails to compile one file." | src/Underwriting.Api/Requests.cs:87 | SDK 8.0.134 failed on an ambiguous string.Split; SDK 8.0.428 built it

## Not run

- The SQL Server store locally: no SQL Server here. The live address reports SQL Server and the Try it steps were done there.
- The .NET Framework 4.8 target: not available here.
- The benchmarks were not rerun.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
