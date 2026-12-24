BACK 10

2 of 10 projects have no false line in the README (genetic-test-status-portal, roadmap-velocity-hiring-planner). A browser was used, but only against the ten apps running locally from commit 07aea02a. The live addresses are refused by this session's network, so Try it is not walked on any live address.

Eight of the ten false lines are picture descriptions that do not match the picture. All Try it steps gave the written result locally.

| Project | False lines | Vague lines | Try it on the live address | Try it locally | Check |
|---|---|---|---|---|---|
| cat-property-bind-workflow | 1 | 1 | not walked | ok | ok |
| cut-line-release-desk | 1 | 0 | not walked | ok | ok |
| flink-tenant-stream-platform | 2 | 1 | not walked | ok | 2 faults: both pictures missing on the branch |
| genetic-test-status-portal | 0 | 2 | not walked | ok | ok |
| inspection-approval-call-desk | 2 | 1 | not walked | ok | ok |
| partner-integration-sprint-planner | 1 | 1 | not walked | ok | ok |
| patient-billing-migration-pipeline | 1 | 0 | not walked | ok | ok |
| reimbursement-ledger-core | 1 | 0 | not walked | ok | ok |
| roadmap-velocity-hiring-planner | 0 | 1 | not walked | ok | 2 faults: both pictures missing on the branch |
| shopify-erp-middleware-desk | 1 | 1 | not walked | ok | ok |

The Check column leaves out address faults. The badge pages, the workflow pages and the ten live addresses could not be reached from here, so they are untested, not wrong.

## False lines

Text:

- `projects/inspection-approval-call-desk/README.md:42` | FALSE | "The opt-out is not stored either" | It is stored. `src/CallEngine.php:58` sets the outcome `opted_out` and `src/Db.php:28` writes it to the table `calls` with the repair order. After step 3 the row was there and **Production view** counted it. What is missing is a check of it before the next call. The second half of the sentence is right.
- `projects/flink-tenant-stream-platform/README.md:40` | FALSE | "A crash of the process itself would lose the log and the checkpoints." | The log is not lost. `src/main/java/platform/Event.java:25` builds the same log from a fixed seed on each run, as line 86 of the README says. The checkpoints and the results would be lost.

Picture descriptions. The pictures compared are the files at the linked address, on main:

- `projects/cat-property-bind-workflow/README.md:18` | FALSE | "A quote with its price factors above a finished bind and its steps" | `docs/main.webp` shows the page before any press: no quote, no price factors, no bind, and **Bind** is greyed out.
- `projects/cut-line-release-desk/README.md:19` | FALSE | "The work list with its red cut line and the written risk statement" | `docs/main.webp` ends at the heading "Risk and dates, in writing". The statement is not in the picture.
- `projects/flink-tenant-stream-platform/README.md:18` | FALSE | "The failure drill result above the table of service levels" | `docs/main.webp` on main shows the two empty forms, with no result and no table.
- `projects/inspection-approval-call-desk/README.md:19` | FALSE | "A simulated call where the customer asks for the price of the tires" | `docs/main.webp` shows "No call yet." and the reply "Yes, do the brakes.", which is the reply that triggers the known fault.
- `projects/partner-integration-sprint-planner/README.md:43` | FALSE | "Two engineers over capacity and two objectives late after a manual change" | `docs/after.webp` shows the untouched sample plan: the same 3 problems, owners and dates as `docs/main.webp`. The manual change in step 3 gives 1 problem, with Marco over capacity.
- `projects/patient-billing-migration-pipeline/README.md:18` | FALSE | "A dry run with row counts per file and the reject report" | `docs/main.webp` shows "Nothing run yet. Start with a dry run.", with no counts and no reject report.
- `projects/reimbursement-ledger-core/README.md:18` | FALSE | "The sample day with three reimbursements, the balances and the ledger" | `docs/main.webp` shows four reimbursements (R1001 to R1004), and the ledger is below the edge of the picture.
- `projects/shopify-erp-middleware-desk/README.md:17` | FALSE | "The order list with one order stuck after the ERP timed out" | `docs/main.webp` shows one order, #1041, with the status "posted". No order is stuck.

## Vague lines

- `projects/cat-property-bind-workflow/README.md:11` | VAGUE | "binds the policy" | A reader outside insurance will not know "bind". Say that the app makes the policy active.
- `projects/flink-tenant-stream-platform/README.md:28` | VAGUE | "can take a minute or two on the small demo server" | Nothing in the repository or `docs/claims.md` supports the time. Not testable here.
- `projects/genetic-test-status-portal/README.md:83` | VAGUE | "run this from the project folder" | The block then starts with `cd projects/genetic-test-status-portal`. From the project folder that line gives "No such file or directory". The lines after it still work. Say "from the repository folder" or drop the `cd`. Run it also has three command blocks where the standard asks for one.
- `projects/genetic-test-status-portal/README.md:96` | VAGUE | "the expected window starts at 8 to 11 days from the reset" | The window runs from day 8 to day 11 (`src/main/java/portal/TestOrder.java:37`). "Starts at" reads as if the start varies.
- `projects/inspection-approval-call-desk/README.md:47` | VAGUE | "A customer who says stop, and the call that ends with nothing approved" | True, but in `docs/after.webp` the box **customer is at 2 a.m. local** is ticked. With that box ticked, step 4 says there is no conversation, so the picture seems to contradict the text.
- `projects/partner-integration-sprint-planner/README.md:24` | VAGUE | "to the other engineer Payment services engineer" | Garbled. Probably "to the other Payment services engineer". The step works once that is guessed.
- `projects/roadmap-velocity-hiring-planner/README.md:33` | VAGUE | "the stream that holds each item up" | Items that are on track show no stream (`web/src/main.tsx:67`), which is 2 of 7 in the sample.
- `projects/shopify-erp-middleware-desk/README.md:22` | VAGUE | "The heading still says "ERP holds 2 sales order(s)"" | It says 1 before the press and 2 after it. "Still" suggests that it was already 2. "Now says" is right.

## Outside the ten README counts

- **Stale lines in claims.md:** eight files say that the pictures "are pending. A script adds them later.", but both pictures are on the branch. This is false, and it is not in the count of 10. The line in `docs/claims.md` is 22 for cat-property-bind-workflow, cut-line-release-desk, genetic-test-status-portal and patient-billing-migration-pipeline, 21 for inspection-approval-call-desk and reimbursement-ledger-core, 19 for partner-integration-sprint-planner and 26 for shopify-erp-middleware-desk. For flink and roadmap the line is right on this branch.
- **Main has moved on:** flink and roadmap on main (12043afe) have pictures and newer README text. Main already corrects `flink:18`, `flink:40` and `roadmap:33`. The README files of the other eight are the same on main, so their findings hold there too.
- **Live addresses to check:** `scripts/live-urls.json` gives eight of these projects an address of the form `<name>.demo.tanglement.ai`, and their READMEs give another. flink has no entry. Roadmap matches. I could not test which ones answer.
- **Tests run here:** cat 5 of 5, cut-line 6 of 6, flink 4 of 4, genetic 6 of 6 and 2 of 2, partner 5 of 5, patient-billing 6 of 6, reimbursement 8 of 8, roadmap 8 of 8 and 3 of 3, shopify 6 of 6. Inspection passes 5 of 9, as its README says.
- **Not run:** the `docker build` lines of cut-line and inspection. The build of cut-line failed because this network blocks its package host. I ran both apps with PHP directly instead. Some Java and .NET builds needed a package mirror or a container, so the printed commands were not all run word for word.
- **Where this file is:** the name `readme-verdict/w2-26` was refused, because it already holds the verdict of the earlier round (4 false lines at 62a8969c). I did not overwrite it. This verdict is on `claude/readme-w2-26-second-review-7nzfy0`. The earlier round called `flink:40` vague. I count it as false.

## What the check should have caught

- The eight stale "pending" lines: compare the word with the files in `docs/`.
- The `cd projects/<name>` after "from the project folder" (vague, not false).
- None of the ten false lines could be caught by a text check. The eight picture descriptions need someone to look at the picture. A useful warning would be a `main.webp` taken before any button was pressed.

Minutes spent: 11, from 18:36:30 UTC.
