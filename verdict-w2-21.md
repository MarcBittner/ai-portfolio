BACK 8

3 of 10 projects have no false line: in-market-offer-desk, major-account-adoption-desk, wallet-rewards-squad-desk. A browser was used, but only on local builds: the live addresses are refused by this session's network, so Try it was not walked live for any project.

Read: `claude/readme-batch-w2-21-d5mfnu` at dedfa61505a7bb268fe2c5f3b44809ac9f03a6c7. Against its base 1f58ae18 it changes ten folders, only README.md and docs/claims.md in each. Nothing else changed.

| Project | False lines | Vague lines | Try it, live | Try it, local build | check.py |
|---|---|---|---|---|---|
| creator-program-roadmap-desk | 2 | 0 | not walked | ok | pictures missing |
| in-market-offer-desk | 0 | 1 | not walked | ok | pictures missing |
| major-account-adoption-desk | 0 | 1 | not walked | ok | pictures missing |
| manga-reader-app-handoff | 1 | 2 | not walked | ok | pictures missing |
| outcomes-assessment-review-agent | 1 | 1 | not walked | ok | pictures missing |
| paid-access-across-stores | 1 | 1 | not walked | ok | pictures missing |
| roof-quote-to-erp | 1 | 0 | not walked | ok | pictures missing |
| shared-canvas-runs | 1 | 0 | not walked | ok | pictures missing |
| test-platform-carveout | 1 | 0 | not walked | fails at step 5 | pictures missing |
| wallet-rewards-squad-desk | 0 | 0 | not walked | ok | pictures missing |

- **check.py:** run with `--no-net`, its only faults are the missing `docs/main.webp` and `docs/after.webp`, two per project. Run with network, every outside address it tried failed (URLError or 403) because of this session's network. That says nothing about the links.
- **Run it and tests:** install, build, test and start worked for all ten. All tests pass, including the three in-market API tests, which need a database and ran on a local PostgreSQL 16.
- **AI features:** no real model was called. The apps ran without a gateway, and the reply checks were tried with made-up replies.
- **claims.md:** I re-ran the main numbers and stub replies, and those hold. I did not repeat every manual step listed there.

## FALSE

- `projects/creator-program-roadmap-desk/README.md:13` | FALSE | "It ranks requests by the work customers do by hand today" | The score is hours plus thousands of dollars at risk, divided by weeks, and the dollars dominate (src/desk.ts:54, 85). On the screen the top row has 14 hours by hand, while the request with 39 hours is fourth. Say it ranks by hours lost and revenue at risk against the effort.
- `projects/creator-program-roadmap-desk/README.md:42` | FALSE | "Spaces do not count." | Only spaces at the start and end are dropped (`reason.trim()`, src/desk.ts:125). The letter a, 13 spaces and the letter b were accepted as a 15 character reason.
- `projects/manga-reader-app-handoff/README.md:86` | FALSE | "Tests: cover the field check, the handoff for each kind of app version, the release table and the server modes." | No test covers Android 4.2, the kind that opens a page but ignores the language. Of the five server modes, slow and empty are not tested (tests/core.test.ts:19-38, tests/server.test.ts:12-17). With both modes and the language note removed from the code, all 12 tests still pass.
- `projects/outcomes-assessment-review-agent/README.md:53-55` | FALSE | "P --> C[Check of quotes and level]", "C -->|clear| Q[Accepted]", "C -->|doubtful| T[Teacher decides]" | The check does not route anything. `review()` sets the route from its own list of reasons (src/agent.ts:46). `check()` runs only when an item is shown, reworded or attacked (src/app.ts:77, 94, src/evalrun.ts:67), and its result never changes the route. Draw accepted and doubtful from the pattern match, and the check as a separate step.
- `projects/paid-access-across-stores/README.md:86` | FALSE | "Tests: cover each rule" | The rule that a canceled plan runs to the end of the paid period is not tested. The only canceled case asserted has a team seat (tests/entitlement.test.ts:25). With canceled plans changed to end at once (src/shared/entitlement.ts:99), all 9 tests still pass.
- `projects/roof-quote-to-erp/README.md:41` | FALSE | "a query in a loop header runs once and is allowed" | True only for a for-each loop. A query in a `while` condition or in the condition of a counting `for` runs on each pass, and the review misses it (src/lib/review.js:67-70). `while ([SELECT COUNT() FROM Account] > 0)` came back with no findings and "Ready for human review". Say "for-each header", and name the other two as a gap.
- `projects/shared-canvas-runs/README.md:34` | FALSE | "Text and model of one step, a preview of its result, and what it was built from" | The panel has no preview. It shows the text, the model when there is a choice, a short result code and the codes it was built from (src/web/Inspector.tsx:66-73). The preview is on the step in the canvas (src/web/CanvasNode.tsx:30).
- `projects/test-platform-carveout/README.md:27` | FALSE | "Set Break the model on purpose to Too slow and press Triage with AI. Fixed rules answer after 1500 ms." | Step 4 ends with **Hostile report** in the box. That text is blocked before the slow mode is reached (src/triage.ts:61-64), so the answer comes at once and the trace has no 1500 ms line. After pressing **Payment bug** first, the trace says "no answer within 1500 ms". Add that press to the step.

## VAGUE

- `projects/in-market-offer-desk/README.md:89` | VAGUE | "only the test buttons can sign" | **Simulate one week of orders** signs orders too (src/app.ts:87-91). Name the buttons, or say "only the app itself".
- `projects/major-account-adoption-desk/README.md:87` | VAGUE | "it receives the account facts and the visitor's IP address" | The address is sent only when the request carries the `cf-connecting-ip` header. In a local run the word "local" is sent (src/app.ts:42).
- `projects/manga-reader-app-handoff/README.md:25` | VAGUE | "The reader lists the fields that are missing." | It lists the first 3 of 10 and then "and 7 more" (src/Reader.tsx:69-73).
- `projects/manga-reader-app-handoff/README.md:39` | VAGUE | "names the ones that are wrong" | Same limit: three are named, the rest are counted.
- `projects/outcomes-assessment-review-agent/README.md:10-11` | VAGUE | "most of it is read late or not at all" | A claim about colleges in general that nothing in the project backs up. "Often read late" is enough.
- `projects/paid-access-across-stores/README.md:40` | VAGUE | "A refund ends access" | It ends that purchase only. A customer with a second valid plan keeps access (src/shared/entitlement.ts:83-112).

The first lines of all ten are clear to a reader who is not an engineer.

## Pictures

All ten READMEs link `docs/main.webp` and `docs/after.webp`, and none of the 20 files exists on the branch. Each claims.md lists them as pending. Both pictures will show as broken until they are added, so they could not be reviewed.

## What check.py should have caught

- **Tests line:** when it says "each" or lists modes, compare the options in the code (app versions, modes, rule flags) with the names used in the tests. This would catch manga and paid access.
- **Bold claims:** the absolute word check covers only sentences that start with the bold text. "Spaces do not count." and "runs once" sit later in the bullet and need no claims.md line.
- **Table rows:** the row check tests the name of the part, not what the row promises. "Preview" could be looked up in that part's component.
- **Try it:** steps are checked for button names only. A scripted walk in order, without resetting between steps, would catch step 5 of test-platform-carveout.
- **Diagram:** only technology names are checked. Arrows with a condition ("clear", "doubtful") could ask for a claims.md line with file and line.

Minutes spent: about 7.
