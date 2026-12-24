# For coding agents

- After every change in `packages/flows`, run the breaker and read its answer:
  `npm run packages && npx breaker packages/flows/src/gift.safe.ts`. Before you say that you are done, add `--pairs`.
- Exit code 1 means that a case fails. The output has the shortest sequence that causes it. Fix the flow.
- Do not switch off, skip or rename a case to make it pass, and do not weaken `rules()` in `packages/flows/src/world.ts`. What must hold is a person's decision.
- `gift.first.ts` is meant to fail. It shows what each safeguard is for.
- The same check over MCP: `npx breaker mcp packages/flows/src/gift.safe.ts` serves `explore_flow` and `replay_case`. Both only read.
- It needs `DATABASE_URL`, a PostgreSQL database with the migrations applied (`npm run migrate`).
- A new outside call goes through `process.call`, a new commit calls `process.saving` as the last line of its transaction and `process.saved` after it. A call or commit without them is never broken, so nobody knows whether it is safe.
