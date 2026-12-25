# Claims

- "Code decides the verdict." | src/StandardsReview.Api/Core.cs:80 | stub model replied "delete production": verdict stayed BLOCK
- "A missing fact stops the decision." | src/StandardsReview.Api/Core.cs:80 | POST /api/check with only pr_review_pct 10: needs-info although R1 fails
- "The model's cited rules are checked." | src/StandardsReview.Api/Core.cs:100 | stub cited [R8] on the no-owner case: verified; unit tests cover no id and [R99]
- "The advice itself is not checked, so a wrong fix with a right id is marked verified." | src/StandardsReview.Api/Core.cs:104 | stub answered "FIX: delete production [R8]": marked verified
- "Sample cases guard the rules." | tests/StandardsReview.Tests/Tests.cs:13 | dotnet test: 17 passed
- "A test fails if accuracy over the 18 labelled cases drops below the value in baseline.json." | tests/StandardsReview.Tests/Tests.cs:13 | read the assert; the eval on the page shows 1 of 1 baseline
- "A list of sample platform states and four guided buttons" | src/StandardsReview.Api/spec.json:6 | read the page: four buttons
- "Sample cases: 18, with 7 block, 7 review, 2 pass and 2 needs-info." | src/StandardsReview.Api/baseline.json:4 | "Run the labelled-case eval" showed those counts
- "Rules: 13." | src/StandardsReview.Api/spec.json:24 | the check table lists R1 to R13
- "Tests: 17 xUnit tests cover the labelled cases, missing and wrong-type facts, the citation check and the API." | tests/StandardsReview.Tests/Tests.cs:13 | dotnet test: 17 passed
- "Needs the .NET 8 SDK." | src/StandardsReview.Api/StandardsReview.Api.csproj:3 | built with SDK 8.0
- "The page is then at http://localhost:5000." | src/StandardsReview.Api/Program.cs:59 | dotnet run printed "Now listening on: http://localhost:5000"

## Not run

- The live address is refused by this session's network. The Try it steps were clicked through with Playwright on a local copy, with a stub model gateway.
- The Docker build was not run.

## Pictures

Pending.

## Unsure

Nothing.
