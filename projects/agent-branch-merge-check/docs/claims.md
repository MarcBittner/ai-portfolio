# Claims in the README, and what was run

The server makes no file to download, so no address ends in .csv, .xlsx, .pdf, .zip or .png.

- "The page says Every test is green. Do not merge all three yet: 12 of 486 tried cases get a decision that no ticket asked for, and in 8 more two tickets disagree." | tests/BranchMerge.Tests/MergeTests.cs:20 | dotnet test, counted by hand in the comments there, and read on the page
- "One line of the merged file changes, and the page says All three branches can go in together." | src/BranchMerge.Api/Sample/repairs.txt:1 | pressed in a browser after choosing BookVisit
- "Press Edit the merged file, change 365 in the condition with DaysLeft to 400, and press Check my edit." | src/BranchMerge.Api/wwwroot/app.js:1 | done in a browser: 24 cases go against the choice
- "The ten tests stay green, but the page reports cases that go against your own choice." | src/BranchMerge.Api/wwwroot/app.js:1 | the same run: 10 of 10 tests pass
- "You get two xUnit tests that fail on the plain merge." | tests/BranchMerge.Tests/MergeTests.cs:65 | The_pinned_tests_fail_before_the_repair_and_pass_after_it
