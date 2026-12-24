BACK 9

# Verdict on README batch w2-25

Branch `claude/readme-batch-w2-25-oiz8fw`, commit 56546c4c. 4 of 10 projects have no false line; 6 projects have 9 false lines between them.
A browser (Chromium) was used, on local copies only: the network here refuses every live address. By the batch rule each project is therefore "Try it not walked". The steps were done as written on a local copy with a fresh session, and all fifty gave the result described.

Scope: the five batch commits change 20 files, a README.md and a new docs/claims.md in each of ten projects. Nothing else is changed.

| Project | False lines | Vague lines | Try it | check.py |
|---|---|---|---|---|
| client-release-health-desk | 1 | 0 | not walked live; local copy ok | ok |
| data-engineer-agent | 1 | 1 | not walked live; local copy ok | ok |
| design-system-agent-bridge | 0 | 0 | not walked live; local copy ok | ok |
| donation-match-desk-ts | 0 | 0 | not walked live; local copy ok | ok |
| field-product-backlog-desk | 1 | 1 | not walked live; local copy ok | ok |
| insurance-certificate-review-queue | 3 | 0 | not walked live; local copy ok | ok |
| integration-delivery-sprint-board | 1 | 0 | not walked live; local copy ok | ok |
| multi-site-unit-rental-console | 0 | 3 | not walked live; local copy ok | ok |
| therapy-match-booking | 2 | 1 | not walked live; local copy ok | ok |
| ticket-vs-problem-desk | 0 | 1 | not walked live; local copy ok | ok |

"check.py ok" means with `--no-net --pictures-pending`. Without those flags it reports two missing pictures per project, and address faults that come from the network here.

## False lines, back to the writer

- `projects/client-release-health-desk/README.md:88` | FALSE | "and 422 for a record with missing fields" | Some missing fields are accepted. The check looks only at a check's `status` and a library's `security` (server/app.ts:21, :23), not at their names. Run: a record with `checks:[{"status":"failed"}]` and `staleDependencies:[{"security":false}]` got 200 and the reason `required check "undefined" failed`.
- `projects/data-engineer-agent/README.md:43` | FALSE | "**The sync stays shut while the data is bad.**" | The sync starts open and stays open until someone approves the pause (src/warehouse.ts:78 `paused ... DEFAULT 0`; src/actions.ts:47). Run on "Customer emails went blank": one check failing, `paused: 0`, and still 0 after the pause was rejected. `reverseEtl` looks only at the pause, not at the checks (src/actions.ts:31). What is true: a resume is refused while a check fails.
- `projects/field-product-backlog-desk/README.md:55` | FALSE | `P -->|quote| R[Role guess by rules]` | The page does not run the rules. It sends the quote to the server (web/main.tsx:56, `POST /api/classify`), and the server makes the guess (src/server.ts:48-51). The arrow has to go through H.
- `projects/insurance-certificate-review-queue/README.md:43` | FALSE | "Only the reset button takes it back, for everyone." | A restart takes it back too (src/server.ts:5 `await seed(db)`), as line 88 of the same README says. Run: harbor-p1 returned to the broker, server restarted, status `pending` again.
- `projects/insurance-certificate-review-queue/README.md:44` | FALSE | "**Loading time follows the queue, not the archive.**" | Not for the filter `Decided by you`. Its query (src/schema.ts:84) reads a customer's whole archive. Run on a fresh database with `explain`: 3,000 documents read, 0 rows returned. The limit does not name this.
- `projects/insurance-certificate-review-queue/README.md:91` | FALSE | "a request can hold at most ... three top-level fields, so one call cannot repeat the reset many times" | A fragment goes around the count, which sees only the direct selections (src/app.ts:24). Run: `mutation{...F} fragment F on Mutation{a:reset b:reset c:reset d:reset e:reset}` ran five resets. The same fields without a fragment were refused.
- `projects/integration-delivery-sprint-board/README.md:39` | FALSE | "**Missing facts are not guessed.**" | Missing blocked days are silently read as "not blocked" (src/initiative.ts:46 tests only when the value is a number). Run: a plan with owners and a contract but no `blockedDays` gave `pass` with no findings. Only owner and contract give "needs-info"; the claim or its limit must say so.
- `projects/therapy-match-booking/README.md:80` | FALSE | "minus the days until the first opening" | The code subtracts the therapist's first working day, booked or not (server/matching.js:33 `p.days[0]`). Run: with both of Dana Whitfield's times on the first day taken, the first opening moved from 25 to 27 December, the score stayed 14, and Dana still ranked above Luis Ortega, who is free on the 26th. Also, the five points are given when no time is preferred ("any").
- `projects/therapy-match-booking/README.md:86` | FALSE | "ten tests cover licensing, ranking, ..." | No test checks the ranking. The one named for it checks only which times and languages are shown (tests/api.test.js:47). Run on a copy with the sort removed and each score set to 0: 10 tests, 10 pass. The same sentence in docs/claims.md is wrong too.

## Vague lines

- `projects/data-engineer-agent/README.md:54-55` | VAGUE | `S -->|plan, summary, SQL draft| M` then `M --> G[Plan check and SQL guard]` | The diagram sends the summary through the check. Line 41 rightly says that it is not checked (src/agent.ts, `narrate`).
- `projects/field-product-backlog-desk/README.md:36` | VAGUE | "Writes the backlog as a Markdown file" | The button shows Markdown text on the page (web/main.tsx:189). No file is written or offered for download there; only `npm run backlog` writes one.
- `projects/multi-site-unit-rental-console/README.md:41` | VAGUE | "**The query plan on the page is the database's own.**" | The one bold claim of the batch without a stated limit. One to name: for "one query per lease" only the payment lookup is explained, not the query that lists the leases (src/incident.ts:58-60).
- `projects/multi-site-unit-rental-console/README.md:88` | VAGUE | "values out of range get an error with a code" | True for numbers outside the coded bounds. `facility=9999` gave 200 and an empty list, though there are 24 sites, and `climate=7` was ignored (src/server.ts:73, :76).
- `projects/multi-site-unit-rental-console/README.md:89` | VAGUE | "They cover each part" | No test calls the occupancy table (`/api/facilities`).
- `projects/therapy-match-booking/README.md:40` | VAGUE | "turns its codes into verified, not covered or pending" | "Pending" comes from no answer, not from a code. There is a fourth result, `unknown_member` (server/eligibility.js:13), which server/app.js:61 handles.
- `projects/ticket-vs-problem-desk/README.md:33` | VAGUE | "plus the ones you add" | A note that matches no problem is not added to the list (web/main.tsx:35).

The first three lines of all ten can be understood by someone who is not an engineer.

## Pictures

All ten READMEs link `docs/main.webp` and `docs/after.webp`. None of the 20 files exists on the branch; each claims.md says they are pending. The links are broken until they are added, and the pictures and their descriptions could not be reviewed.

## Commands and tests

Each project's Run it commands were run on Node 22.24, and each app started. The port was changed so that they could run side by side, and data-engineer-agent was started with a gateway address that does not answer. All tests passed: client 10, data engineer 6 and evals 25/25, design system 8, donation 10, field 12 and evals 16/16, insurance 13 (MongoDB 7 in Docker), integration 9, multi-site 7, therapy 10 (also on Node 20.20), ticket 9. `npm test` fails on Node 22 in the field and therapy projects, as their READMEs say. No model was available, so statements about model answers were checked in the code and tests only.

## Faults in the apps, not in the READMEs

- integration-delivery-sprint-board: one bad plan stops the server for everyone. `POST /api/initiative/check` with `{"teams":[null],"deps":[]}` ended the process (src/app.ts:21 has no error handling). README line 88 says that the contents are not checked, but not that this happens.
- insurance-certificate-review-queue: the fragment gap above also lets one call repeat the reset or the measurement.
- ticket-vs-problem-desk: package.json:6 says `"license": "MIT"`, while the badge and the LICENSE file say proprietary.

## What the check could have caught

- A bold claim without "The limit:" (multi-site line 41): count them per claim.
- "Only" in a claim or its limit (insurance line 43): add it to the absolute words. "Cannot" in Technical details (insurance line 91) escapes too, because only bold claims and table rows are checked.
- "tests cover X" (therapy line 86): ask for a file:line of an assertion for each X.
- A diagram arrow that leaves the page and skips the server node, when the page calls `/api/...` for it (field line 55).
- The license in a manifest against the license badge.

Minutes spent: 8.
