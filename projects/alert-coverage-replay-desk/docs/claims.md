# Computed statements in the README, and what was run for them

- "Read the dark bar: 16 of 216 critical alerts were opened late, while 99.2% of all alerts were on time." | web/src/sample.test.ts:18 | `npm test`: 53 of 6,880 alerts late
- "Every target is met, and somebody is always on the queue." | web/src/sample.test.ts:32 | `npm test`: the applied plan leaves 0 empty minutes; the plan with Mexico 30 minutes earlier leaves 600
- "One change closes it." | web/src/sample.test.ts:45 | `npm test`: only the US evening moves, by 60 minutes
- "Three hires without it cost more and still miss the targets." | web/src/sample.test.ts:52 | `npm test`: $272,000 a year against $23,339
- "With a limit of 1% that takes 299 cases without a miss." | web/src/replay.test.ts:106 | `npm test`: 298 cases are not enough
