# Claims

- "The banner says \"Release blocked: 4 of 4 cases leave a customer with the wrong balance.\"" | src/scenarios.ts:27 | local step 1
- "The first case shows PASS and the banner counts 3 of 4." | src/handler.ts:44 | local step 2
- "The banner reads \"Release ready: every balance matches the bank.\"" | web/app.tsx:75 | local step 3
- "**Database filters guard the writes.** Apply once and check the balance while spending are part of the balance update itself, and a held deposit is refused by the same filter." | src/handler.ts:44 | npm test on MongoDB 7.0.24
- "The limit: a copy that arrives after the first was saved is refused even with the safeguard off, so the case sends copies together." | src/handler.ts:41 | read apply
- "**The replay stages the collision.** Deliveries that arrive together all read before any of them writes." | src/replay.ts:19 | local step 1 gave USD 750.00
- "**Amounts can be read as whole pence or cents.** The exact reader takes up to two decimals without floating point." | src/money.ts:3 | npm test amounts
- "The limit: a signed amount such as "abc" gets a server error, not a clean refusal." | src/money.ts:5 | signed event with amount abc returned 500
- "Once a deposit is in, a reversal's amount is taken as sent, and a second reversal under a new event id takes the money again." | src/handler.ts:59 | one 10.00 deposit, two reversals: balance -10.00
- "**The release settings are replayed in CI.** `release.json` says which safeguards are on, and `npm run eval` fails if a case is wrong." | src/gate.ts:12 | npm run eval; scripts/ci/run-project.sh runs the eval script
- "The last 8 runs, shared by visitors" | src/app.ts:11 | read the route

## Not run

- The live demo: the old address did not answer. The Try it steps were run on a local build against MongoDB 7.0.24.
- The `infra` test and `docker build`: not run.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
