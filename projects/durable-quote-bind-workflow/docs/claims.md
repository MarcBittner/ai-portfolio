# Claims

- "The sample cleaning business is quoted $75.96 for one month." | test/app.test.ts:67 | live address: $75.96
- "The quote is declined because liability cover is not filed in LA." | src/rating.ts:39 | live: "general liability is not filed in LA"
- "The event chain keeps two charges. The workflow resumes and keeps one." | src/scenarios.ts:36 | live: 2 and 1
- "The change is blocked: a rejected policy leaves the customer charged." | src/gate.ts:40 | live: "Blocked by policy system rejects the bind"
- "Both calls name the same workflow." | src/workflow.ts:56 | live: workflow_id 3 twice
- "Business type, state and revenue from the model must be supported by the text." | src/intake.ts:69 | read checkModel; test with unsupported fields
- "Limit: the check does not know which of two dollar amounts is the revenue." | src/intake.ts:84 | read: any amount in the text passes
- "Premiums and declines come from code." | src/rating.ts:44 | test: premiums deterministic
- "The gate verdict comes from the replay." | src/gate.ts:51 | live and test: three blocked, one ships
- "Limit: the four changes are settings written in advance, and the diff shown is text." | src/gate.ts:9 | read CHANGES: cfg plus a diff string
- "With no model answer the page says so." | src/intake.ts:108 | test without a model: keyword rules source
- "Each finished step is written to a journal." "A resumed run skips the steps in it." | src/workflow.ts:120 | test: crash replays validate and rate
- "A temporary error gets up to five attempts, with waits that double." "A declined card gets one." | src/workflow.ts:133 | test: declined card tried once on the safe config
- "The workflow refunds a charge when issuing the policy fails for good." | src/workflow.ts:144 | live: status compensated
- "A charge whose reply was lost on all five tries is not in the journal, so it is not refunded." | src/workflow.ts:143 | read fail(): refund needs a journaled charge
- "Reusing a key with other valid details returns the first workflow." "Once 200 workflows are stored, agent binds are refused." | src/workflow.ts:51 | read start(): conflict returns the old id
- "A scenario, gate or cutover run starts from a cleared database." | src/scenarios.ts:94 | read runOn: resetDb first
- "There is no sign-in, and visitors share one database." | src/server.ts:19 | read routes
- "Tests:** 11 tests. `npm run eval` runs seven cases on both designs." | test/app.test.ts:27 | `npm test`: 11 passed; eval 7/7
- "seven cases, six of them with a fault or a repeat, each run on both designs with a trace." | src/scenarios.ts:15 | live eval table of 7
- "Twenty sample binds are split between the two designs." | src/cutover.ts:16 | live tallies sum to 20

- "A policy whose reply was lost that way stays issued after its refund." | src/workflow.ts:143 | second reader: 1 refund and 1 policy

## Not run

- `npm start` and a local server in a browser: the Try it steps were run on the live address. `npm ci`, `npm test`, typecheck and `npm run eval` were run.

## Pictures

Pending. main.webp: after step 3. after.webp: after step 4.

## Unsure

Nothing.
