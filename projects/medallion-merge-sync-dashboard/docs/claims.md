# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "Loading the same export again changes no rows." | lib/merge.ts:3 | `npm test`, 9 tests passed; pressed Replay export 2: 0 rows changed
- "Cleaned rows are matched by their own key, and a row replaces another only if it is newer." | lib/merge.ts:7 | `npm test`, 9 tests passed, including a stale duplicate
- "Order still matters: loading export 2 before export 1 gave slightly different ad spend and hours, because some rows changed without a newer time." | lib/merge.ts:7 | loaded the exports in reverse order: ad spend and hours differed
- "A bad row does not stop the load." | lib/pipeline.ts:53 | `npm test`, 9 tests passed; loaded export 2: one row set aside
- "It fails the cleaning step, is counted, and the rest go through." | lib/pipeline.ts:53 | loaded export 2: one row set aside
- "The page shows the count but not the row, so finding it means looking in the first layer." | lib/pipeline.ts:53 | read the code: only the count is kept
- "A table has one owner." | lib/governance.ts:28 | `npm test`, 9 tests passed
- "The table list is checked before each load, and a table that mixes sources needs a written decision." | lib/pipeline.ts:82 | `npm test`, 9 tests passed, including a table without a decision
- "The check covers the list, not who writes to a real warehouse." | lib/governance.ts:28 | read the code: it reads the table list only
- "The dashboard reads a copy." | lib/repository.ts:9 | `npm test`, 9 tests passed; loaded exports and compared the totals
- "A sync step carries the combined table over, so the totals are not read from the warehouse tables." | lib/sync.ts:8 | `npm test`, 9 tests passed
- "That is a rule in the code, not a permission: here both live in the memory of one server." | lib/store.ts:11 | read the code
- "The page opens on port 3000." | package.json:7 | `npm run dev`: opened on 3000
- "Tests: 9 tests cover replays, stale rows, the bad row, both data paths, table owners and totals." | test/pipeline.test.ts:11 | `npm test`, 9 tests passed

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- The files under `infra`: not applied, there is no account for them.
- The generated SQL: not run, there is no warehouse.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
