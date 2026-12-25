# Claims

Run on a local copy under a JDK 21 container, and the Try it steps on the live address.

- "A retried accepted wager is not charged again." | src/main/java/lab/Engine.java:144 | same key sent twice, the second with stake 9999 and price 1: REPLAY, balance unchanged; again after 30 refused requests: REPLAY
- "An old price is not charged." | src/main/java/lab/Engine.java:152 | wager with price 1: 409 PRICE_CHANGED with the current price, balance unchanged
- "Money is kept in whole numbers." | src/main/java/lab/Engine.java:14 | read the ledger; `/api/invariants` after the runs: holds true
- "Locks are split by account." | src/main/java/lab/Engine.java:141 | read; load runs locally and live, global lock was faster in two of them
- "**Limits:** a stake is at most 50000 cents, each account starts with 500000 cents, and the limiter holds 20 requests and refills 10 per second." | src/main/java/lab/Engine.java:17 | stake 50001 sent: 422 STAKE_LIMIT; limiter run: 20 pass, 20 get 429, 10 after one second
- "The release bar judges the split-lock design only: expected counts, money kept, and a 99th percentile call time of 5 ms or less, counted in whole microseconds." | src/main/java/lab/Server.java:180 | read `releaseBar`, built from the first run only; `Load.passes` at src/main/java/lab/Load.java:16
- "**Access:** there is no sign-in." | src/main/java/lab/Server.java:92 | asked for the token of account 17 with no header and got it

## Not run

- None. Java was run in a JDK 21 container, not a locally installed JDK.

## Pictures

- pending

## Unsure

- A refused wager being judged again on resend is from reading `seen.put`, which is reached only on acceptance.
