# Claims

Tests (7) and the run were done in a JDK 21 container with PostgreSQL 16; the Try it steps on the live address.

- "**The debit is written down before the bank is called.**" | src/main/java/repayment/Runs.java:71 | test with four runs at once passed; second press kept the count at 4
- "**No answer from the bank is its own state.**" | src/main/java/repayment/Runs.java:76 | M-3004 read unanswered, then Paid after the check, count 4
- "**A balance must leave a cushion.**" | src/main/java/repayment/Collection.java:10 | M-3002 moved, M-3005 sent to a person
- "**The history lookup has an index that holds what it returns.**" | src/main/resources/db/migration/V2__member_history_index.sql:1 | 20 rows with the index, 100,000 without
- "**Data:** it is reset when the app starts, and visitors of the live demo share it." | src/main/java/repayment/Seed.java:24 | read
- "Two members read **Paid**, two **Moved to next payday**, one **Needs a person** and M-3004 reads **Bank did not answer**." | src/main/java/repayment/Seed.java:34 | live walk

## Not run

- `docker run` of the database was done with the same image on a private container network, not on port 5432. `gradle test` and `gradle bootRun` ran in a container.

## Pictures

- pending

## Unsure

- What a crash between the write and the answer leaves behind is read from the code.
