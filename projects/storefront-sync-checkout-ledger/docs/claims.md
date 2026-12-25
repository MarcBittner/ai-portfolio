# Claims checked

- "The database holds the money rules." | migrations/001_init.sql:8 | live step 4: a zero price refused by the database rule
- "Prices must be above zero, stock cannot go negative and a payment key makes one order." | migrations/001_init.sql:36 | npm test "the same payment key, even sent at once, makes one order and one charge"; live step 2
- "Ledger lines cannot be updated or deleted." | migrations/001_init.sql:110 | psql update and delete against a local database: both "the ledger is append-only"
- "A trigger refuses both, and each entry has to add to zero." | migrations/001_init.sql:105 | same, and npm test "the database refuses an unbalanced or edited ledger entry"
- "A lost card payment reply leaves an unknown order." | src/checkout.ts:133 | live steps 1 and 2
- "A late row or a zero price does not undo the good rows." | src/catalog.ts:63 | live step 4: 3 updated, 1 added, 1 ignored, 1 refused
- "A refund takes back its reward without a negative balance." | src/checkout.ts:164 | npm test "reward credit already spent comes off the refund instead of going negative"
- "The order is unknown and Money check shows the provider holding $34.00 more than the ledger." | src/seed.ts:13 | live step 1
- "$22.00 goes back to the card and $1.10 of reward is taken back." | src/checkout.ts:164 | live step 3

## Not run

Every Try it step was run on the live address. npm ci, npm test (12 of 12, local PostgreSQL 15), npm run build and npm start were run.

## Pictures

Pending.

## Unsure

Nothing.
