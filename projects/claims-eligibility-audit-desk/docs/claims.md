# Claims in the README

- "No model is called anywhere in this demo." | src/sqlgate.ts:6 | searched src and web for fetch and model clients: the only fetch is the page calling its own server
- "Your own SQL runs against a throwaway copy of three views." | src/reports.ts:56 | runSandboxed on "SELECT name FROM members" answered "no such table: members"; sqlite_master listed only the three copies
- "The views are copied into a new in-memory database that holds no member names or birth dates." | src/db.ts:80 | listed v_claims columns: claim_ref, member_ref, dos, cpt, three amounts, plan
- "A gate reads the query first, and plain code decides." | src/server.ts:111 | POST /api/sql and the four proposal buttons on the live demo
- "It reads and runs the first 2,000 characters, and there it refuses a second statement, write keywords, comments and the `members` and `audit` tables." | src/sqlgate.ts:13 | live proposals and reviewSql on "SELECT 1 -- x", "SELECT * FROM v_claims, members"
- "Limit: it matches words, so a quoted or comma-joined table name can slip past." | src/sqlgate.ts:22 | reviewSql passed "FROM v_claims, sqlite_master" and FROM "sqlite_master"
- "A cutover is refused while a member has no plan." | src/migration.ts:101 | live demo after three backfills: "cutover refused: 4 members have no plan_id"
- "It also compares row count and paid total between the old and new read paths." | src/migration.ts:105 | read the code; the live cutover passed it
- "Triggers refuse UPDATE and DELETE on audit rows, and each row after the first carries the hash of the one before." | src/db.ts:29 | live "Try to edit row 1": "audit rows are append-only"; npm test tries UPDATE and DELETE
- "Changing the time, actor, action or detail of a row breaks the chain." | src/audit.ts:25 | npm test forges a detail and verify reports row 1
- "Limit: removing the newest rows, or rewriting rows along with their hashes, goes unnoticed, and **Reset data** drops the trail." | src/audit.ts:25 | verify on the first two of three rows returned ok; reset closes the database at src/server.ts:74
- "It is refused because 4 members still have no plan." | src/db.ts:44 | live demo, same steps as Try it

## Not run

- Nothing under Try it was skipped. The steps were run on the live demo.
- The idle expiry and the session cap were read in the code, not run.

## Pictures

pending

## Unsure

