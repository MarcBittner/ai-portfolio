# Claims checked for README.md

The app ran against PostgreSQL 16 with the built page. A browser script did the Try it steps. Calls were also sent to the API and SQL straight to the database.

- "Sending a record again adds no entry." | src/main/kotlin/books/Books.kt:70 | Sent the 36 records again five times, four of them at once: 37 entries before and after. The changed figures case is covered by a passing test.
- "The database guards the ledger." | src/main/resources/schema.sql:63 | Ran UPDATE, DELETE, an unbalanced INSERT and an INSERT into a closed month: refused. Added two balanced lines to an entry in a closed month: accepted. TRUNCATE: accepted.
- "The model posts alone only where it proved itself." | src/main/kotlin/books/Categorizer.kt:45 | Read the Categories tab: four categories pass, repairs has 8 right of 11 and says a person decides.
- "Repairs scored 8 of 11, so a person decides." | src/main/kotlin/books/Categorizer.kt:12 | Read in the Categories tab.
- "All 36 records are received a second time, and no new ledger entry is made." | src/main/kotlin/books/Sample.kt:106 | Read in the page: 36 records received, 0 new ledger entries.
- "A deposit counts as a match up to 3 days after the payout, and up to $100 short." | src/main/kotlin/books/Books.kt:20 | Read the two constants: 10,000 cents and 3 days.
- "Unmatched payouts and deposits are tried again after each delivery." | src/main/kotlin/books/Books.kt:213 | Sent a deposit first and its payout after it: matched when the payout came.
- "Order of arrival can still change the result: a short match is taken at once and not looked at again." | src/main/kotlin/books/Books.kt:224 | Sent payouts of $9,640.00 and $9,600.00 and a deposit of $9,600.00. Deposit last, first, or the three at once: exact match. Deposit between the payouts: the first is $40.00 short and the second stays open.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built. Dependencies for the Gradle build came through a local mirror of the public repository.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- A code comment says that no caller can skip the ledger rules. The added lines above show a gap, so the README says less.
- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
