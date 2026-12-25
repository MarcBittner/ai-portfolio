# Claims, for the reviewer

- "A retry reuses the same key." | renew.go:182 | live safe run: "retrying with the same key"
- "In safe charging, the key sent to the processor comes from the run and the member, so a second try returns the first charge." | renew.go:182 | go test; live safe run
- "a new run makes new keys and charges the batch again, because the due date is not moved" | renew.go:182 | two safe runs in a row each charged 200
- "A database row decides who charges." | renew.go:183 | safe run with Redis stopped: 200 charges, none twice
- "A Redis lease lets the second worker skip a member early, and a unique row in PostgreSQL holds the line when Redis is down." | renew.go:176 | TestSafeRunHoldsWithoutRedis; Redis stopped
- "if a worker stops after writing the row and before charging, nothing in that run retries that member" | renew.go:183 | read chargeSafe
- "A repeated webhook is applied once." | renew.go:225 | safe run: "seen before, ignored"
- "A partial index finds who is due." | schema.sql:12 | live compare: index scan on subscriptions_due
- "members charged more than once reads 200 and the ledger does not match the processor" | renew.go:142 | live walk
- "The same faults now give 200 charges, no double charges and a matching ledger." | renew.go:174 | live walk and local
- "Lost replies alone still charge 25 members twice." | renew.go:140 | live walk: 25; TestLostReplyAloneDoubleChargesOnlyWithANewKey
- "A batch of 200 due members, the faults you pick, six totals and one member's story" | web/index.html:86 | live walk
- "Old runs are deleted after 20." | renew.go:90 | read
- "every eighth member loses the first reply" | renew.go:140 | read loseReply

## Not run

- `go run .`: the built binary was run instead, with the database and Redis on other local ports.
- The Docker image was not built.

## Pictures

Pending.

## Unsure

- None.
