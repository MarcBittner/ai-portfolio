# Claims checked

- "The same request key returns the same job." | src/pipeline.ts:24 | local: key z1 sent twice with different bodies returned job 1 both times
- "A retry skips finished steps." | src/pipeline.ts:32 | live step 3: attempt 2 finished; npm test "a lost GPU worker retries without double-billing finished steps"
- "A repeated charge line is not written." | src/db.ts:24 | read the ledger_once constraint; bun test "re-running a finished job adds no cost lines"
- "Stems are served for players." | src/server.ts:63 | live probe: 200, 206 and 304; an unrendered stem gave 404 locally
- "The first attempt fails after billing one GPU second, and the second attempt finishes." | src/pipeline.ts:57 | live step 3
- "a partial one (206) and a cached one (304)" | src/server.ts:63 | live probe

## Not run

Every Try it step was run on the live address. bun install, bun test (10 of 10), bun run build and bun start were run.

## Pictures

Pending.

## Unsure

Nothing.
