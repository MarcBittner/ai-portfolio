# Claims

Checked with Node 22 and MongoDB 7.0.14: `npm run lint`, `npm run build`, `npm run test:unit` (30 of 30 pass), and a Chromium walk of the live address.

- "A replayed trigger returns the first order." | server/service.ts:201 | live: Duplicate trigger left one order and logged "placed no new order"
- "Each order has a key built from the rule and the price step, plus a trigger id for a hand firing, and MongoDB holds a unique index on it." | server/service.ts:72 | live log showed key r-dca:0:manual-1
- "The limit: pressing a fire button again places a new order, and a replay is refused once the rule is deleted." | server/service.ts:366 | read the code (manual counter); live: a later Fire with late fill made ord-0002
- "A retry after a timeout reuses that key." | server/service.ts:243 | live: attempt 2 returned the existing exchange order X-0001
- "The simulated exchange keeps one order per key, so the retry gets the order it already has." | server/service.ts:74 | same run
- "The limit: a real exchange would need to do the same. In this simulation only a first attempt can time out." | server/service.ts:299 | read the code: attempts after the first run as ok
- "A repair adds ledger entries." | server/service.ts:462 | live: Repair with adjusting entry turned both mismatches to match
- "The limit: the application works this way, but the database itself does not stop an edit, and Reset session clears the ledger." | server/service.ts:87 | read the code: wipe deletes ledger rows; no database rule
- "The browser imports the same module the server runs." | web/src/Builder.tsx:2 | read the import; build passed
- "4000 deliveries arrive, 2000 orders are stored and 2000 duplicates are refused." | server/service.ts:482 | live run showed these three numbers
- "A session holds up to 30 rules and 300 run log orders." | server/service.ts:22 | read the code (RULE_CAP, ORDER_CAP)
- "It offers no tool that places an order." | server/mcp.ts:3 | read the tool list: list_orders, get_order, reconcile_status

## Not run

- `npm test` and the browser tests in `e2e/`: not run here. `npm run test:unit` was run.
- `docker build`: not run, images are not built here.

## Pictures

- pending

## Unsure

- none
