# Claims

- "The payment notice is only a hint." | src/checkout.ts:182 | live demo: lost notice, then Run recovery gave Covered
- "A double click does not charge twice." | src/sim.ts:13 | npm test, double click on Pay
- "One charge and one policy per order are database keys" | src/db.ts:30 | read the schema
- "A repeated notice is ignored." | src/checkout.ts:119 | npm test, repeated notice
- "One caller at a time asks the insurer about an order." | src/checkout.ts:135 | read issue(); npm test
- "A timeout means unknown, not failed." | src/sim.ts:41 | live demo: timeout, then recovery issued the policy
- "When three attempts end without cover, any policy is cancelled and the money refunded." | src/domain.ts:10 | live demo: insurer down, Refunded
- "Prices four insurers from the car value and claim-free years" | src/domain.ts:12 | Get quotes showed four
- "Deletes the orders and puts the three sample orders back" | src/checkout.ts:241 | Reset sample data
- "Driver names and plates are kept, and the page shows the newest 25 orders to visitors." | src/checkout.ts:203 | read the board query
- "The demo stops taking new orders at about 500, until a reset." | src/checkout.ts:55 | read createOrder

## Not run

- Run it: `git clone` was not run; a copy of the folder was used, with a local PostgreSQL 15.
- Try it: all five steps were done on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.
