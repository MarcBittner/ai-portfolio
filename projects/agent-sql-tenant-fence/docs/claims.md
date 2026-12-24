# Claims in the README and what was run

- "It runs 29 attacks and 120 random queries." | src/app/cases.ts:4, web/src/api.ts:56 | Counted the entries of CASES (29). Pressed the button in the container: the screen says 149 queries.
- "With the fence it counts 84 payouts and gives nothing away." | src/adapters/sample.ts:84 | By hand: 6 merchants x 14 payouts = 84. psql in the container: 84 rows for each platform. test/database.test.ts runs the probe.
- "Without the fence the query fails with "division by zero"." | src/app/examples.ts:39 | Pressed Error probe for Harborline. The payout of $12,845.17 belongs to another platform, counted with psql.
- "The fence is tested before the agent's condition." | src/core/fence.ts:52 | test/database.test.ts runs the same probe with and without OFFSET 0 on PostgreSQL 17: 84 against error 22012.
- "two model calls of at most 12 seconds each" | src/adapters/gateway.ts:17 | Container with a gateway that accepts and stays silent: the built-in rules answered after 12.3 s.
