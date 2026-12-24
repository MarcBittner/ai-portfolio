# What backs the claims in the README

- "By day, by month started, or all or nothing on a count day" | lib/plan.ts:26 | `npx vitest run tests/plan.test.ts`
- "The bank gets the same key every time." | lib/engine.ts:105 | `npx vitest run tests/engine.test.ts -t "does not pay twice"`
- "A stopped worker cannot come back and write." | lib/engine.ts:92 | `npx vitest run tests/engine.test.ts -t "back from the dead"`
