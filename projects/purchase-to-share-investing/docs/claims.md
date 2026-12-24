# Claims

Run on a local copy (Node 22, MongoDB 7) with a scripted Chromium.

- "A purchase sent twice is bought once." | server/db.ts:78, server/pipeline.ts:34 | Pressed Send last purchase again: a Duplicate step was added, still 5 orders and 5 entries. The limit is read from the index: a new transaction id is a new row.
- "A lost broker reply does not cause a second buy." | server/pipeline.ts:59, server/pipeline.ts:87 | Reply lost, then paid: 6 orders and 5 entries for about 2.5 seconds, then 6 and 6. `npm test` covers it too.
- "A forged card event is refused before it is saved." | server/app.ts:51 | Pressed Send a forged purchase: refused, counts unchanged. The limit is read from the signature function, which covers the body only.
- "A gap between broker and ledger is shown." | server/pipeline.ts:174, server/app.ts:100 | Watched the counts differ during a lost reply.
- "Pay with **Reply lost**, pause that shop before the retry, and the order stays out of the ledger." | server/pipeline.ts:85 | Did exactly this: the purchase became Not invested and the books stayed different, because the pause is checked before the existing order is looked up.
- "After 3 tries the purchase moves to **Needs a person**." | server/pipeline.ts:5 | Broker down, then paid: gave up after about 9 seconds.
- "**Tests:** 11 tests cover duplicates, signatures, the retry limit, a lost reply, unknown shop names, and one visitor reading another's account." | test/api.test.ts:69 | `npm test`: 11 passed against a real MongoDB.

## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- Nothing.
