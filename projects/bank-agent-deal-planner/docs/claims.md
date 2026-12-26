# Claims in the README

- "The plan adds $275,000 a year." | web/src/io.test.ts:15 | by hand: 124,000 + 72,000 + 65,000 + 14,000
- "Serving the biggest deal first adds $138,000." | web/src/engine.ts:173 | by hand: dispute chat 124,000 + review meetings 14,000, the other chosen deals are blocked
- "The deal enters the plan, the plan now adds $463,333, and a yellow line names the deal it pushed out." | web/src/engine.ts:125 | pressed in Chromium; by hand 1,900,000 x 20% x 2/3 = 253,333 + 124,000 + 72,000 + 14,000
