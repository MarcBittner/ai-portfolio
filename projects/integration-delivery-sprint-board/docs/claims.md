# Claims

Runs were made on a local copy with the commands under Run it. A Chromium browser did the page steps.

- "**Missing facts are not guessed.**" | src/initiative.ts:39, src/initiative.ts:8 | Page run: "Forget an owner" gave needs-info even with a missing contract in the same plan. Attempt to break it: a plan with no teams and no dependencies gave pass, which is the stated limit.
- "**A gate names the gaps it finds.**" | src/board.ts:21 | Page run: INT-4 to deployed was refused with two reasons, then with one after the alert was ticked, then accepted.
- "**The server owns the rules.**" | src/board.ts:20, src/router.ts:30 | Direct requests from design to test and from test back to build: both answered 409. Attempt to break it: INT-2 with its contract unticked still moved from build to test, which is the stated limit.
- "**Review notes explain the damage.**" | src/review.ts:3, src/review.ts:17 | Page run: four notes, unhandled-fetch first. Attempts to break it: a fetch with a status check and a catch was flagged, and an eval call was not. Both are in the stated limit.
- "You get four notes, with the one to fix before merge at the top." | src/review.ts:25 | Page run: "4 note(s), 1 to fix before merge".
- "**Sprint load:** the sample holds 26 points of 28." | src/board.ts:15, src/board.ts:31 | Page run: "Sprint load: 26 of 28 points".
- "**Tests:** nine tests cover the readiness rules, the review notes, the gates, the sprint load and the server's answers." | test/core.test.ts:8, test/core.test.ts:74 | `npm test`: 9 tests, 9 pass.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.

## Pictures

Pending: `main.webp` and `after.webp`.

## Unsure

None.
