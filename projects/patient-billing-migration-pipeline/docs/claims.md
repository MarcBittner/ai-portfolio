# Claims

Run on 24 December 2026 against `dotnet run --project src/Migration.Api` with a real PostgreSQL, with Chromium for the page.

- "**A dry run uses the same code as a load.**" | src/Migration.Api/Pipeline.cs:106 | dry run: would add 1476, 2900 and 2865 rows. The later load added the same numbers. xUnit DryRunWritesNothingAndPredictsTheLoad passes
- "**A failed load can be run again.**" | src/Migration.Api/Pipeline.cs:144 | failed after 2 batches, then loaded: 1000 already there, 7241 of 7241 rows. A repeat of the corrected load added 0 and changed 0. xUnit RerunAfterAFailureFinishesWithoutDuplicates passes
- "The line under the table says that 1000 of 7241 rows are in PostgreSQL." | src/Migration.Api/Pipeline.cs:20 | read on the page after "Load, but fail part way"
- "The first 1000 patients count as "Already there", the rest are added, and the database matches the export." | src/Migration.Api/Pipeline.cs:104 | read on the page after the next Load
- "The table shows what a load would add, and the **Reject report** says "260 rows refused" with the line, the column and the reason." | src/Migration.Api/Contract.cs:108 | read on the page: 25 patients, 100 orders and 135 billing rows
- "The repaired rows are added and 60 billing lines change." | src/Migration.Api/SampleData.cs:50 | read on the page: 60 changed in billing
- "**A load ends with a comparison.**" | src/Migration.Api/Pipeline.cs:13 | break attempt: loaded the first export after the corrected one: 7500 of 7241 rows, "does not match this export"
- "**Going live needs a matching load.**" | src/Migration.Api/Onboarding.cs:64 | pressed Mark provider live right after a reset: refused. xUnit LiveNeedsACleanLoadAndIsCountedBySegment passes

## Not run

- Every step on the live address https://patient-billing-migration-pipeline-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.
- Two wrong amounts that cancel out: the sample exports have no such case. The sentence follows from the comparison, which reads a count and a sum.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. The older statement that the printed rules cannot drift from the checks was removed. The rule sentences are text beside the column type, and the check reads the type.
