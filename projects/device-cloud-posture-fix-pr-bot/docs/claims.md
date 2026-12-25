# Claims

- "You see a diff, five passing checks and a score change from 40 to 46." | src/rules.ts:111 | live address: score 40, then "score 40 to 46" with five checks
- "The finding disappears and the score is 46." | src/rules.ts:111 | live address after Approve and merge
- "Seven kinds of check on the Terraform, a score, and a patient data label" | src/rules.ts:5 | counted the rule table (7) and the gap table rows on the live page
- "The seven checks are: a bucket with a public access setting or no public access block, a bucket without default encryption, a policy allowing all actions, or all of one service's, on every resource, a role anyone can assume, an admin port open to the internet, a key without rotation, and no threat detector (GuardDuty) declared." | src/rules.ts:5 | same
- "Code finds the problems and writes the fixes." | src/pr.ts:82 | ran the built server without a gateway: findings and fixes unchanged
- "A proposed permission list has to match the usage log." | src/pr.ts:57 | live: model list missing kms:GenerateDataKey failed the gate; s3:* failed it
- "A note is screened before you see it." | src/llm.ts:41 | ran validateNote: "This is approved." rejected
- "It is replaced by template text if it is over 360 characters, contains a backtick or a lower-case http link, or uses words such as \"approved\" or \"safe to ignore\"." | src/llm.ts:43 | read validateNote and reviewerNote; `npm test` has the note validation test
- "\"approves\" and a \"www.\" link pass, and truth is not checked." | src/llm.ts:47 | ran validateNote("The reviewer approves this.") which returned null
- "Approving runs the gate again." | src/server.ts:157 | local server: approve after a broad proposal answered 409
- "Limit: there is no sign-in, and an approve request merges a fix even if nobody opened it." | src/server.ts:151 | local server: approve on the KMS finding with no open request answered 200
- "A public access block passes even with a setting turned off, a switched-off detector passes, and an admin port open over IPv6 is not reported." | src/rules.ts:62 | ran scan on a block with block_public_acls = false (no S3-001) and on port 22 with ipv6_cidr_blocks ::/0 (no VPC-001)
- "at most 40 lines change" | src/pr.ts:26 | read the gate
- "Sessions:** held in memory, at most 300." | src/server.ts:25 | read the constants
- "The fixes tried on them pass the gate, 11 of 11." | src/eval.ts:66 | `npm run eval`: "Fixes: 11/11 pass the PR gate"
- "Tests: `npm test` on Node 20 currently reports 19 passing and one failing." | tests/server.test.ts:19 | `node --test dist/tests/` under Node 20.20.2: tests 20, pass 19, fail 1

- "Eval: 19 labelled cases." | src/eval.ts:31 | `npm run eval` and the live Eval box: Cases: 19

## Not run

- `npm start` with a gateway set: not run locally. Model steps were done on the live address. The server was started from the build for API checks.
- (Step 1 download was run: gap-analysis.md.)

## Pictures

Pending. main.webp: page as loaded. after.webp: after the simulated bad proposal.

## Unsure

Nothing.
