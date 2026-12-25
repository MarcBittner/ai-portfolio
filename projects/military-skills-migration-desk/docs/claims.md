# Claims

- "On **1 Regression run**, read the headline: 39 of the 40 records differ from the Java application." | src/Migration.Api/Core.cs:66 | live: headline read "39 of 40"
- "Tick **Count the boundary day**, then **Truncate credit hours per course**. The count stays at 39 after the first and drops to 3 after the second." | src/Migration.Api/Core.cs:33 | live: ticked in order, 39 then 3
- "Tick **Ignore case in occupation codes**. The headline says that all 40 records match." | web/src/app/app.component.html:18 | live: "All 40 records match the Java application"
- "The old code is the reference." | src/Migration.Api/Program.cs:53 | local: dotnet test with LEGACY_URL, 7 passed; all fixes gave 0 differences
- "The .NET app sends the records to the running Java program and compares the five fields of each answer." | src/Migration.Api/Core.cs:11 | read Result and Compare()
- "A difference names its cause." | src/Migration.Api/Core.cs:71 | live: SM-104 listed two causes
- "A faster query has to return the same rows." | tests/Migration.Tests/SqlTests.cs:61 | read the asserts; ci.sh runs it against SQL Server 2022

- "Press **Reset to first port**, then press record SM-104 in the table. The old Java page and the new Angular view of that person appear." | web/src/app/app.component.ts:80 | live: pressed SM-104 after reset, both panels showed

## Not run

- The query test against a real SQL Server.
- The Docker image.

## Pictures

- pending

## Unsure

- none
