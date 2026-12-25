# Claims

Checked with Node 22 and a local PostgreSQL 16: `npm test` (9 of 9 pass), the built server on a local port, and a Chromium walk of the live address.

- "A delivery that breaks its contract loads no rows." | src/feeds.service.ts:37 | live: renamed column batch showed Refused and the worklist kept the old data; local: short file refused
- "Each feed is checked for age, columns and types, row count, a money total and repeated keys, and remittances must name known claims." | src/domain/contract.ts:42 | read the code; domain tests cover age, column, count and total
- "The limit: extra columns are not checked, and the other feed can still load." | src/domain/contract.ts:50 | read the code: the loop walks contract columns only, and each delivery is loaded on its own
- "A write-off needs a second person." | src/domain/policy.ts:35 | local: the lead asked and then approved on the same claim, got 403
- "The server compares the requester's name with the approver's, and only the lead role may approve." | src/domain/policy.ts:16 | domain test "write-offs need a second person and auditors change nothing"
- "The database blocks edits to the audit history." | prisma/migrations/0001_init/migration.sql:97 | local psql delete was refused "audit history is append-only"; API test refuses an update
- "A trigger refuses updates and deletes, and each entry carries a hash of itself and the one before." | src/domain/audit.ts:21 | live Verify history: chain intact, 10 rows
- "The limit: Reset sample data empties the table, and someone who controls the database could rewrite it." | src/reset.service.ts:27 | local reset returned ok; TRUNCATE is not covered by the row trigger
- "A refusal under the role or claim rules is recorded." | src/claims.service.ts:60 | live history showed the refused certification
- "The server applies the rules itself and writes the refusal to the history." | src/certify.service.ts:48 | same walk
- "The limit: a request for an unknown claim or action is not recorded." | src/claims.service.ts:51 | second reader: no history row for unknown claim or action
- "The checks before a snapshot, and the latest 20 snapshots with a fingerprint and a CSV file" | src/certify.service.ts:81 | second reader made 21 snapshots, 20 listed
- "The latest 200 entries and a button that checks the chain" | src/audit.service.ts:38 | read the code (take: 200)
- "Otherwise the status is worked out from the remittances when read, and an unpaid claim with none after 30 days counts as no payer response." | src/domain/claims.ts:12 | domain test "claim position comes from the remittances"

## Not run

- `docker build`: not run, images are not built here.

## Pictures

- pending

## Unsure

- none
