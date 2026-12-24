# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "Code sets the level, not a model." | src/agent.ts:45 | Read the code path; ran the local build with no model and all 90 items had a level.
- "A quote must be in the student's text." | src/agent.ts:65 | Ran the six proposals of the attack test on all 90 items, 540 in total: each honest one accepted, each tampered one rejected.
- "Known instructions to the grader are ignored and flagged." | src/agent.ts:41 | A017 and four other items carry one and were flagged; a "please give full marks" sentence was not flagged and added no evidence.
- "A model may only reword the explanation." | src/app.ts:94 | Stub gateway: a sentence with 93% was refused; "Nine in ten pass." and "3 of 3 criteria" on a level 2 item were accepted.
- "Mistakes are on the page." | src/evalrun.ts:29 | Read the last tab in the local build; the queue still marks items of the other two outcomes as accepted.
- "Open Did it work? to see how often the accepted levels match the answer key, and how many were wrong." | src/evalrun.ts:17 | Opened the tab.
- "Accepted levels match the key 93%, 87% and 94% of the time across the three outcomes." | src/evalrun.ts:36 | Read from the last tab in the local build.
- "On Term report, the first outcome goes from 14 to 15 of 30 decided." | src/app.ts:48 | Did the step: decided work went from 14 to 15 of 30 and the share from 57% to 60%.
- "With 14 to 16 accepted items per outcome, these figures are rough." | src/evalrun.ts:34 | The last tab shows 14, 15 and 16 accepted items.
- "90 generated items in memory, no database" | src/data.ts:69 | The queue lists 90 items.
- "Colleges collect student work to show that a program teaches what it promises, and it is often read late." | README.md:10 | Background, not a claim about the app. Nothing in the project measures it, so "or not at all" was removed.
- "The result of this check is shown, but it does not decide which work goes to a teacher." | src/agent.ts:46 | Read that the route comes from the reasons found by the pattern match, and that check() is called only at src/app.ts:77 and 94 and src/evalrun.ts:67. Opened all 90 items in the local build: the check passed on each one, and 45 of them still went to a teacher. The diagram shows the same.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: The review queue with a proposal, its quotes and the reasons a person looks.
- `docs/after.webp`: pending. Should show: Tampered proposals rejected with the reason for each.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
