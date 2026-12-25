# Claims

- "**A balance is a sum of entries.**" | src/ledger.js:180 | live demo: Hand-edit a bad row turned the badge to BROKEN
- "No balance column exists." | src/ledger.js:8 | read the schema
- "**A transfer and its entries are written in one database transaction.**" | src/ledger.js:106 | npm test: 16 pass
- "**A repeated key returns the transfer it first posted.**" | src/ledger.js:108 | live demo: two replays; locally k1 with another amount gave key_reuse
- "**A withdrawal that would leave a user below zero is refused.**" | src/ledger.js:112 | live demo: overdraw and race refused
- "**Undo adds rows.**" | src/ledger.js:152 | live demo: second Reverse gave already_reversed
- "Shows each balance and the 25 newest transfers" | src/ledger.js:171 | read the code
- "**Amounts** are whole cents, and the entries of one transfer must add to zero." | src/ledger.js:102 | read the code

## Pictures

Pending.
