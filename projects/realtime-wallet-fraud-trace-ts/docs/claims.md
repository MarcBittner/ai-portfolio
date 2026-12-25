# Claims

- "A play or payout cannot overdraw a wallet." | src/ledger.ts:48 | npm test 14/14
- "One larger than the balance is refused." | src/ledger.ts:72 | live demo: new-key retry refused
- "A chargeback can take a wallet below zero." | src/ledger.ts:82 | live demo trace showed balance -775
- "A repeated request key is not paid twice." | src/ledger.ts:62 | live demo Double-submitted payout
- "Once a request is posted, a repeat of its key returns that entry and writes nothing, even if the rest differs." | src/ledger.ts:62 | read
- "Edits to old entries show." | src/ledger.ts:95 | live demo Edit entry 0: broken at #0
- "The check cannot catch removal of the newest entries or a rewrite that recomputes the later hashes, because no copy of the latest hash is kept elsewhere." | src/ledger.ts:95 | read verify()
- "The rules are plain thresholds." | src/rules.ts:15 | read LIMITS
- "Each fires once per player, so later repeats raise nothing new." | src/rules.ts:47 | read raise()
- "The five rules are: more than 20 plays in one second; payouts adding up to at least 90% of deposits, within 10 minutes of the first deposit, with less staked than deposited; three or more accounts paid out from one device; a chargeback after a payout; and at least 30 plays that returned over 140% of the stakes." | src/rules.ts:15 | read LIMITS and observe(); live demo raised four of them
- "Then open port 3000 on your machine, or the port you set in `PORT`." | src/server.ts:112 | read
- "Limits: one traffic request writes at most 20,000 plays, and a request body is limited to 2048 bytes." | src/server.ts:9 | read

## Not run
- `npm start`: not started locally; Try it was done on the live demo. `npm install`, `npm test`, `npm run typecheck` were run on Node 22.

## Pictures
pending

## Unsure
- none
