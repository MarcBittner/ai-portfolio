# Claims checked for README.md

- "Tested with Node 22.24; `package.json` asks for 22.18 or newer." | package.json:5 | npm test on Node 22.24.0 passed
- "When a configuration rule refuses a change, the answer names it." | src/engine.ts:170 | live demo: refund-required, qty-below-sold and price-jump listed
- "A new draft is saved even when it breaks them, and a live event skips the past on-sale date rule." | src/server.ts:60 | double-book button gave 201 with issues; PUT with no config gave 500
- "On a live event, a date move needs an `approvedBy` value unlike the actor name." | src/engine.ts:197 | self-approval refused, ops-lead accepted; an approver called "anyone" also accepted
- "Each save is compared with the one before, so several smaller raises add up unchecked." | src/engine.ts:98 | three saves took General from 85 to 112 with no approver
- "A repeated sale key does not sell again for the same event." | src/engine.ts:231 | same key twice: replay true; same key with another tier: replay true, nothing sold
- "Each hash covers the previous hash, sequence number, actor, action, event and detail." | src/engine.ts:160 | read the hash input
- "The time is left out, the app does not verify the chain, and sales and refused changes are not audited." | src/engine.ts:160 | read; audit after sales and refusals held only create and update entries
- "a draft copy of a live event blocks edits that keep its venue and date." | src/engine.ts:75 | posted a copy of event 1, then a fee edit on event 1 got venue-double-booked
- "Tests: 7 tests cover publishing rules, clashes, stale saves, live changes, sales and alerts." | test/desk.test.ts:21 | npm test: 7 pass
- "Press **Cut Harbor General to 300**." | src/engine.ts:96 | live demo showed the refusal
- "It is refused: 312 tickets are already sold." | src/engine.ts:137 | live demo

## Not run

- `npm start` on port 8080: run with PORT set to another port.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

Deleted after the third second-reader round: the Events row, the version claim, the price-approval wording, the sold-tier and cancel limits, and the drafts-hold-venues sentence.
