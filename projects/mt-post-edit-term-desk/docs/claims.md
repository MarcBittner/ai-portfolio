# Computed numbers in the README, and what was run for them

- "In line 2 the German number is 1,000,000 times too large: a trillion is a "Billion" there." | web/src/engine/engine.test.ts:167 | 1.5e18 divided by 1.5e12 by hand; `npm test`
- "Ten more lines close." | web/src/desk.test.ts:13 | lines counted by hand, then `npm test`: 11 confirmed with line 2
- "Lines 3, 6 and 8 come back." | web/src/desk.test.ts:20| `npm test` and the same clicks in a browser against the container
- "The card also says that a plain search finds nine lines, and that four of them must stay as they are." | web/src/engine/engine.test.ts:111 | lines with the word counted by hand, then `npm test`
