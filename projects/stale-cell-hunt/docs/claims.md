# Where the README's claims are backed

- "compares every formula cell with SQLite" | web/src/hunt.ts:15 | `staleCells` goes through every formula column and row after each edit; `npm test`
- "The page opens on a recalculation patch that passes its 9 tests." | web/src/samples.ts:55 | the test "lets every version pass the tests that came with it" in web/tests/hunt.test.ts
- "Now no cell is stale, but deleting one order recalculates 1,001 cells instead of 2." | web/src/hunt.ts:291 | seed 1 in the browser at 1360 and 390 px, and in web/tests/hunt.test.ts
- "17 formulas in random pairs run through both, on thousands of random edits, with a rule that recalculates correctly." | web/tests/hunt.test.ts:167 | the test "agrees with SQLite on every formula, sheet and edit", which also asks for more than 5,000 edits
- "A rule that recalculates everything leaves no stale cell." | web/tests/hunt.test.ts:148 | the test "calls a rule that recalculates everything right but wasteful"
- "After every edit SQLite works out all formulas from nothing, so it has no shortcut that could be wrong in the same way." | web/src/oracle.ts:52 | `Oracle.apply` runs one UPDATE without a filter for each formula
- "The page's security policy blocks calls to other servers." | src/stalecell/main.py:11 | tests/test_server.py, and a rule with `fetch` in the browser was refused
