# Where the README's claims are backed

- "compares every formula cell with SQLite" | web/src/hunt.ts:15 | `staleCells` goes through every formula column and row after each edit; `npm test`
- "The page opens on a recalculation patch that passes its 9 tests." | web/src/samples.ts:55 | the test "lets every version pass the tests that came with it" in web/tests/hunt.test.ts
- "Now no stale cell is found, but deleting one order recalculates 1,001 cells instead of 2." | web/src/hunt.ts:306 | seed 1 in the browser at 1360 and 390 px, and the test "finds no stale cell in the third" in web/tests/hunt.test.ts. By hand: 1,000 totals and the one tax that reads the changed total, instead of one total and one tax
- "1,000 sheets agree with SQLite, and the measured edits recalculate no cell for nothing." | web/src/hunt.ts:307 | the test "finds nothing wrong with the last versions" with three seeds, and "names a small waste too" for a rule with one cell too many
- "17 formulas in random pairs run through both, on thousands of random edits." | web/tests/hunt.test.ts:207 | the test "agrees with SQLite on every formula, sheet and edit", which also asks for more than 5,000 edits
- "A rule that recalculates everything leaves no stale cell." | web/tests/hunt.test.ts:188 | the test "calls a rule that recalculates everything right but wasteful"
- "After every edit SQLite works out all formulas from nothing." | web/src/oracle.ts:60 | `Oracle.apply` runs one UPDATE without a filter for each formula
- "It makes five edits of each kind and shows one." | web/src/hunt.ts:304 | `price` makes five tries; the one shown is one with waste, if there is any
- "Later hunts replay the last 20 first." | web/src/main.ts:103 | the test "plays kept cases first" in web/tests/hunt.test.ts; the page keeps `slice(-20)`
- "The page's security policy blocks calls to other servers." | src/stalecell/main.py:11 | tests/test_server.py, and a rule with `fetch` in the browser was refused
