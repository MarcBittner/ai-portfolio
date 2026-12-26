# Claims in the README

- "The plan looks for the best mix over two quarters." | web/src/engine.ts:174 | web/src/engine.test.ts, "matches a full search on random companies"; the sample plan by hand: -58,716 + 140,228 + 24,552 + 318,000 + 177,912 + 303,000 = $905k, as on the page
- "The claim is $1.10M a year, and the pilot backs $372k." | web/src/sample.ts:28 | by hand: 22 min x $58/60 = $21.27, less 2/240 x $140 = $1.17, less $0.60 = $19.50; low end $14.29 x 26,000 = $372k
- "Fewer than 30 cases on a side count for nothing." | web/src/engine.ts:35 | web/src/engine.test.ts, "counts nothing from fewer than 30 cases a side"
- "Each one offered was planned again and fits, and the cost of a contract engineer comes off the plan." | web/src/engine.ts:441 | web/src/explain.test.ts, "shows the same worth after a way out is taken as when it was offered, and keeps the contract's cost"
- "Tests compare it with a full search on 150 random companies." | web/src/engine.test.ts:95 | npm test
- "The limit: a search is cut off after 100,000 steps, and the page then says that a better plan may exist." | web/src/engine.ts:32 | web/src/engine.test.ts, "gives up in time on a list it cannot search, and says so"; a list of 14 hard requests was also loaded in the browser
