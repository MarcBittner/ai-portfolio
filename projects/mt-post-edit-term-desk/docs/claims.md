# Computed numbers in the README, and what was run for them

- "In line 2 the German number is 1,000,000 times too large: a trillion is a "Billion" there." | web/src/engine/engine.test.ts:167 | 1.5e18 divided by 1.5e12 by hand; `npm test`
- "Ten more lines close." | web/src/desk.test.ts:14 | lines counted by hand, then `npm test`: 11 confirmed with line 2
- "Lines 3, 6 and 8 come back." | web/src/desk.test.ts:20| `npm test` and the same clicks in a browser against the container
- "The card also says that a plain search finds nine lines, and that four of them must stay as they are." | web/src/engine/engine.test.ts:111 | lines with the word counted by hand, then `npm test`

- "**Numbers** are compared by value, so 1.5 trillion equals 1.5兆 and 4.5 million equals 4,5 Mio." | web/src/engine/review.test.ts:31 | failed before the change, passes now with `npm test`
- "A version such as TLS 1.3 is copied as it is." | web/src/engine/review.test.ts:14 | failed before the change, passes now with `npm test`
- "XLIFF 2.0 is refused, and so is a file for another region, such as es-MX." | web/src/engine/review.test.ts:46 | `npm test` and both files pasted into the page
