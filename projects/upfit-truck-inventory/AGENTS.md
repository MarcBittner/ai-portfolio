# Rules for coding agents working on this project

- Fit and payload arithmetic lives in `src/UpfitInventory.Api/Domain.cs` (`FitRules`). Never copy it into a query, a controller or the web app.
- A change to the rules must keep every signed-off case in `RuleReview.cs`. Do not edit a case to make a change pass; ask the person who signed it off.
- `IStore` has two implementations. Change both, and run the API tests against SQL Server, not only in memory.
- Every write that changes a truck increments `Version` and calls `Search.Invalidate()`.
- SQL takes parameters only. No string concatenation of input.
- Model output is untrusted: show it only after `Listing.Problem` returns nothing.
- Ask the running app about fit through `POST /mcp` (`find_trucks`, `check_fit`) instead of guessing.

Run all tests: `dotnet test tests/UpfitInventory.Tests` (set `SQLSERVER_CONNECTION` to include SQL Server). Web: `cd web && npm run typecheck && npm run build`.
