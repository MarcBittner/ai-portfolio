# What backs the claims in the README

- "In `reports` the tests run 100 % of the lines and notice 4 of 96 wrong changes." | tests/rights.test.ts:53 | `npm run build` measures it, the row `reports` on the first screen shows it
- "So 6 of 6 is too little to judge." | src/core/rights.ts:49 | tests/rights.test.ts, and the three examples under the table on the page
- "A part needs 30 wrong changes, and the lower end of the 95 % interval above 80 %." | src/core/policy.ts:53 | tests/rights.test.ts
- "Then press **Measure again**: in `call-transfer` agents may now merge, and the share of covered merge requests goes from 11 % to 26 %." | src/core/rights.ts:197 | pressed in a browser at 1360 and 390 px, tests/recovery.test.ts
- "On the sample that is about 1,100 test runs in place of 49,932." | src/engine/measure.ts:164 | 657 wrong changes times 76 tests is 49,932. Three builds needed 1,067 to 1,096, because the order of the quickest tests varies
- "On 379 changes that both make, the results agree." | docs/COMPARED-WITH-STRYKER.md:5 | `npm run compare`, and tests/recovery.test.ts asks for 95 % on each run
