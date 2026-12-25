# Claims

- "The index is checked against a plain scan." | tests/SearchDesk.Tests/CoreTests.cs:18 | dotnet test, 11 passed
- "A short query falls back to a scan." | src/SearchDesk.Api/Engine.cs:124 | pressed al (too short) on live
- "A record sent again unchanged is skipped." | src/SearchDesk.Api/Engine.cs:84 | sample batch: 5 unchanged
- "In an accepted batch, a record that fails a check is listed with its reason." | src/SearchDesk.Api/Engine.cs:186 | sample batch: 2 rejected, 500 added
- "Production queries are shown, not run." | src/SearchDesk.Api/Engine.cs:167 | read
- "It times nine queries both ways." | src/SearchDesk.Api/Bench.cs:10 | ran benchmark on live

## Not run

## Pictures
pending

## Unsure
