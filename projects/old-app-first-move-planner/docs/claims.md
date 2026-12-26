# Claims in the README

- "That would tear 137 transactions apart, because 10 tables hang together." | web/src/sample.test.ts:18 | by hand: 44 + 36 + 29 + 21 + 4 + 3 committed transactions of six endpoints that would stay behind
- "The answer is now yes, and 45 of 55 open tickets leave the old app in time." | web/src/sample.test.ts:29 | by hand: 26 + 11 + 6 + 2
- "Order: up to 7 groups, the search covers all orders." | web/src/plan.ts:114 | npm test compares the chosen order with each order of three groups
