BACK 4

8 of the 10 projects have no false line. A browser was used, but only against local copies: this network refuses the live addresses, so Try it was not walked on any live site.

Read: branch `claude/readme-w2-26-wjjrqc` at 62a8969c. The batch commits touch only `README.md` and `docs/claims.md` of the ten projects.

| project | false lines | vague lines | Try it (live) | Try it (local copy, Chromium) | check |
|---|---|---|---|---|---|
| genetic-test-status-portal | 0 | 0 | not walked | ok | pictures missing |
| partner-integration-sprint-planner | 0 | 3 | not walked | ok | pictures missing |
| flink-tenant-stream-platform | 2 | 1 | not walked | differs at step 1 | pictures missing |
| roadmap-velocity-hiring-planner | 2 | 1 | not walked | ok | pictures missing |
| cat-property-bind-workflow | 0 | 0 | not walked | ok | pictures missing |
| inspection-approval-call-desk | 0 | 0 | not walked | ok with the server clock set to 18:00 UTC | pictures missing |
| cut-line-release-desk | 0 | 0 | not walked | ok | pictures missing |
| shopify-erp-middleware-desk | 0 | 1 | not walked | ok | pictures missing |
| patient-billing-migration-pipeline | 0 | 0 | not walked | ok | pictures missing |
| reimbursement-ledger-core | 0 | 1 | not walked | ok | pictures missing |

"Pictures missing": `docs/main.webp` and `docs/after.webp` do not exist in any of the ten. This is counted once below, not in the vague column. The check's only other faults were address failures caused by this network (live sites, img.shields.io, github.com actions pages).

## Findings for the writer

FALSE

1. `projects/flink-tenant-stream-platform/README.md:22` | FALSE | "Press **Run failure drill**. Two Flink jobs run, one clean and one with a failure." | With the default settings the press starts no job. The server runs that drill at startup (`App.java:32`), and the press returns the saved result (the `CACHE` lookup, `App.java:91`). `platform_drills_total` in `/metrics` was 1 before the press and 1 after it. The result shown is right. Say that the default drill ran at startup, or have the reader change a setting first.
2. `projects/flink-tenant-stream-platform/README.md:42` | FALSE | "A default drill wrote 52 times into 48 rows." | The number of writes changes from run to run. Twelve default drills gave 48 writes seven times, 52 three times, 50 once and 56 once, always into 48 rows. The page itself showed 48 writes into 48 rows, so a reader is likely to see no overwrite. `docs/claims.md:8` already says the number depends on the checkpoint. Drop the 52, or say it varies.
3. `projects/roadmap-velocity-hiring-planner/README.md:86` | FALSE | "the page then shows a server error until you press **Reset sample data**" | Wrong in two ways. Cancelling one of the hires also clears the error. After a page reload only "The server answered 500." is shown, with no button at all, so Reset cannot be pressed (`web/src/main.tsx:31`; the sixth hire throws at `src/Planner/Domain/Planning.cs:28`). `docs/claims.md:10` repeats "until a reset".
4. `projects/roadmap-velocity-hiring-planner/README.md:34` | FALSE | "Up to four single changes that help the first late or risky item" | The code picks the first late item that was promised to a customer, and only then other items (`src/Planner/Domain/Planning.cs:57`). In the sample data the first late or risky row is Wave picking (At risk, priority 2), but Trade-offs is about Two-way ERP sync (priority 4).

VAGUE

5. `projects/roadmap-velocity-hiring-planner/README.md:33` | VAGUE | "Due date, forecast, status and the stream that holds each item up" | The stream is shown only for items that are not On track (`web/src/main.tsx:67`).
6. `projects/flink-tenant-stream-platform/README.md:40` | VAGUE | "A crash of the process itself would lose the log and the checkpoints." | The log is rebuilt from a fixed seed (`Event.java:26`), so the default log comes back after a restart. The checkpoints and results are what is lost.
7. `projects/partner-integration-sprint-planner/README.md:24` | VAGUE | "change **Delegated to** to the other engineer Payment services engineer" | Hard to read. Name the person or the option to pick, in the words on the screen.
8. `projects/partner-integration-sprint-planner/README.md:39` | VAGUE | "This holds for the button only." | The forecast follows the same rules (`src/SprintPlanner.Api/Planner.cs:94` and `:108`), as line 38 says.
9. `projects/partner-integration-sprint-planner/README.md:77` | VAGUE | "Requests run one at a time behind a lock." | `/health` does not take the lock (`src/SprintPlanner.Api/Program.cs`). Say "plan requests".
10. `projects/shopify-erp-middleware-desk/README.md:22` | VAGUE | "The heading still says "ERP holds 2 sales order(s)"" | It said 1 before the press. "Now says 2" is what the reader sees.
11. `projects/reimbursement-ledger-core/README.md:41` | VAGUE | "**A retry does not pay twice.**" | The claim does not say when it stops being true. Keys live in the in-memory database (`src/main/resources/application.properties:1`), so a restart or a reset forgets them.
12. All ten READMEs, both picture links | VAGUE | "docs/main.webp", "docs/after.webp" | The files do not exist yet, and `docs/claims.md` calls them pending. The links are broken until they are added, and nobody has checked the pictures against the text.

## What was run

- Tests, all passing: partner 5, shopify 6, patient-billing 6 (real PostgreSQL), roadmap 8 plus the web tests (real MariaDB), flink 4, cat 5, reimbursement 8, genetic (Gradle tests on real PostgreSQL, 2 web tests), cut-line 6 with a database.
- inspection-approval-call-desk: 9 tests, 3 errors and 1 failure, exactly as its README says.
- Run it blocks: the .NET, Java and Flink commands work. Ports were changed so the apps could run side by side.
- Not proven: the `docker build` blocks of inspection-approval-call-desk and cut-line-release-desk. Both builds stopped while downloading packages; for cut-line-release-desk this network refused the Alpine package host. Both apps were run with PHP directly instead.
- Repeat claims tried with parallel requests. Genetic, six copies of one event: applied once, two answered HTTP 500, as its README says. Cat, six binds with one key: one policy. Reimbursement, eight deposits with one key: money moved once.
- The first three lines of all ten can be understood by a person who is not an engineer.

## False statements the check should have caught

- Line 2: flag a claims line whose "what was run" part takes back its own sentence ("depends on", "varies", "about").
- Line 3: flag "until you press X" and "only X" unless a claims line says which other ways were tried, a page reload included.
- Line 4: flag "the first ..." in a table row unless a claims line names the code that picks it.
- Line 1: a check of text cannot see this one. A walk could compare a run counter before and after the press.

Minutes spent: about 15.
