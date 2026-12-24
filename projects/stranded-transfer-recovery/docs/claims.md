# What was run to check the README

- "Transfer TR-1001 is outcome unknown, and its $250,000.00 sits at Payout partner A." | src/desk.ts:253 | Opened the page. By hand: 25,000,000 cents is $250,000.00; the three ledger lines go customer, on-ramp, wallet, partner A
- "The screen reads "Bank payments in the partners' records: 1"." | test/desk.test.ts:48 | npm test, and the three steps pressed in the browser
- "The worker skips 4 finished steps and repeats the payout request with the same key." | src/desk.ts:150 | By hand: screen, hold, convert and send are finished, the payout is not. The same number on the page
- "Partner A has received 2 requests and paid the bank once." | test/desk.test.ts:93 | npm test, and pressed in the browser
- "Reads the partner's record and changes nothing at the partner" | src/partners.ts:34 | Read the method: one SELECT, no write. Asked twice about a lost request: still no record
- "After the restart: two requests, one bank payment" | test/desk.test.ts:105 | npm test, and read in the picture
- "Another route or a refund opens only after the partner's final answer." | src/rules.ts:15 | npm test: both refused after each of the three timeouts. A refund is also refused after a "no record" answer
- "A step's result, its ledger line and the new status are saved in one database transaction." | src/desk.ts:159 | A test makes the status update fail: no result and no ledger line remain, and a restart finishes the transfer
- "The server keeps the 100 most recent visits, and a restart clears them." | src/server.ts:9 | npm test opens 101 visits and the first is gone. Restarted the container: a button on the old page did nothing and said so
