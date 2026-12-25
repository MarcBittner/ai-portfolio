# Claims, for the reviewer

- "The close checks the clearing balance, not only the list of cards." | store/store.go:301 | go test ./...; curl close with 7 open: refused; after all posts: closed
- "Charges go into a processor clearing account and bank deposits take them out." | store/store.go:112 | read Reset; trial balance on the live Close month screen
- "The close is refused while a card is open, debits and credits differ, or that balance differs from the charges still in transit." | store/store.go:301 | checklist of three; live close with 7 open: refused. Unequal debits were not produced, read only
- "One adjustment per break." | store/store.go:42 | second post: 409; six posts at once: one 200
- "The journal entry has a unique key in the database, so a second post of the same break is refused." | store/store.go:42 | curl post twice: 200 then 409 "already posted"
- "A closed month takes no new adjustment." | store/store.go:317 | curl post after close: 409 "November is closed"
- "Posting and closing both lock the month's row in the database before they act." | store/store.go:317 | read lockOpenPeriod, called by Post and ClosePeriod
- "The sample entries are tested." | recon/recon_test.go:35 | go test ./recon: PASS
- "A Go test checks that each proposed entry balances, and that together they leave the clearing account equal to the money in transit." | recon/recon_test.go:35 | go test: PASS
- "The banner says 7 breaks stop November from closing, with $33.97 unexplained." | web/src/main.tsx:91 | live walk after Reset data: 7 and $33.97
- "It is refused: the checklist is not complete, with 7 open." | store/store.go:372 | live walk: error text shown
- "The button changes to Posted and the banner counts 6." | web/src/main.tsx:120 | live walk
- "Unexplained reaches $0.00 and the banner says November is ready to close." | web/src/main.tsx:92 | live walk
- "The checklist shows three ticks and the audit trail lists what was posted." | store/store.go:301 | live walk
- "Up to 40 journal entries, with posted adjustments first" | web/src/main.tsx:146 | live Journal tab
- "The contract fee is 2.9% plus 30 cents, rounded half up." | recon/recon.go:21 | TestFeeRoundsHalfUp passed
- "The database tests are skipped without MYSQL_DSN" | store/store_test.go:13 | read

## Not run

- `go run .`: the built binary was run instead, on port 8077, with the same MYSQL_DSN. The database container was started with the printed command.
- The Docker image was not built.

- "wait about 30 seconds here" | store/store_test.go:17 | a reader ran the tests 14 s after starting the database: both failed; 1 s later they passed

## Pictures

Pending.

## Unsure

- None.
