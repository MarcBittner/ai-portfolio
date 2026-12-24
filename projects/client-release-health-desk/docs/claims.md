# Claims

Runs were made on a local copy: `npm ci`, `npm run build`, `npm start`. A Chromium browser did the page steps.

- "**The verdict is worked out, not typed in.**" | src/core/gate.ts:43, src/core/gate.ts:76 | Verdicts followed the signals through all Try it steps. Attempt to break it: `POST /api/gate` with empty `flows` and `checks` answered `promote`, which is the stated limit.
- "**More users means new evidence.**" | src/core/gate.ts:91, src/core/gate.ts:73 | Widening Android to 50% showed "0 of 2000 sessions needed at this stage" and disabled the widen button; one hour of traffic (4,200 sessions) cleared it.
- "**Each problem has an owner.**" | src/core/gate.ts:58, src/core/gate.ts:66, src/core/gate.ts:71 | Read each reason on the Android and Web cards: flows named the product team, the rest the platform team.
- "**A build pipeline gets the same answer as the page.**" | server/app.ts:58, src/ui/App.tsx:26 | Both import `evaluate`. `GET /api/releases` gave promote, halt and hold, as the three cards did.
- "**Sizes:** a rollout goes from 1% to 10%, 25%, 50% and 100% of users." | src/core/gate.ts:38 | Read `STAGES`; the page went from 25 to 50 and then offered 100.
- "**Tests:** ten tests cover the three starting verdicts, the block on widening a stopped release, the wait after widening, the fixes, the rollback rule and the API's handling of bad input." | tests/gate.test.ts:12, tests/api.test.ts:19 | `npm test`: 10 tests, 10 pass.
- "A record gets 422 when a required field is missing. The name of a check or a library is not required." | server/app.ts:9, server/app.ts:21, server/app.ts:23 | Left out each field of a full record in turn, on a local run: 422 for every top-level field, every flow field, a check's `status` and a library's `security`. 422 too for version and flows missing together, and for the platform written `IOS`. Accepted with 200: a check without `name`, a library without `name` or `behind`, and an empty version text.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.

## Pictures

Pending: `main.webp` and `after.webp`. The old `docs/screenshot.png` is no longer linked.

## Unsure

None.
