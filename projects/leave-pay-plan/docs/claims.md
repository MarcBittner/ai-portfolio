# Claims behind the README

Numbers not found literally in the code, tests or data:

- 20,800 | tests/leave.test.ts, totalPay 12 * 1400 + 8 * 500; read from the running app
- 27 | src/release.ts sampleCases: 3 reasons x 3 states x 3 people; read from the running app

Counted in the code: eight questions are the reason, state and first day plus the five `NUMBERS` in web/main.tsx; four rules are `FIELDS`.

## Corrected sentences

- "which sample cases change before a rule does" | src/release.ts:69-80 | read in the code and on the live page
- "All visitors share the rules, so start clean" | src/app.ts:9-10 | with another visitor's rules in place the live headline said $19,800; after these four presses it said $20,800, and step 3 found 3 of 27
- "The due dates are fixed day counts in the code, shown without a reason." | src/plan.ts:103-114 | read in the code; the live page lists no reason for them
- "The full answer stays on the screen, and the app contacts no one." | src/plan.ts:56, 100 and web/main.tsx, `needsPerson` | a 16 week health leave on the live page shows the notice under the full answer; the code has no outgoing call
- "If one of the 27 gets less pay or protection, the server refuses to publish without a written note." | src/app.ts:36-38 | done in Try it step 4, and asserted in tests/leave.test.ts
- "They are all 12 week leaves, so a loss that hits only longer leaves is not caught." | src/release.ts:59 | on the live address the server published Cedar at 11 weeks with no note, logged as "No sample case got worse"; a 16 week health leave went from 13 protected weeks and $16,800 to 12 and $15,400
- "The error uses the field's name in the code" | src/plan.ts:135 | sent 5000 hours to the live address

## Not run

Every Try it step was done on the live address, and every command under Run it was run (on another port), on Node 20 (not Node 22).

## Pictures

Taken by me from the live address with headless Chromium: main.webp in step 1, after.webp in step 4.

## Unsure

Nothing.
