# Claims

- "The model only proposes field names." | src/scope.ts:62 | npm test; live proposal showed refused fields
- "The database decides what a read returns." | src/db.ts:37 | npm test (allow list holds even if a consent row names more)
- "It applies when the query runs as the reader role; code that skipped that switch would see the whole table." | src/api.ts:51 | read readRecord and db.ts policy
- "A read is logged as it happens." | src/api.ts:56 | npm test; live log showed the reads
- "Each log row is chained to the one before." | src/api.ts:96 | live owner edit reported broken at entry 1
- "Sharing takes a separate consent call." | src/server.ts:59 | proposeScope writes no consent; /api/consent does

## Not run

- Container build.

## Pictures

Pending.
