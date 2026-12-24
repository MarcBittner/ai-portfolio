# Claims in the README and what backs them

- "With the hours given, 526 of 1,720 letters wait." | web/src/store.test.ts:51 | vitest, and read from the page in the running container
- "In the Haitian Creole box, press **Plan the fixed text**: 26 fewer letters wait this week, and more are freed next week." | web/src/store.test.ts:51 | vitest: 526 becomes 500; read from the page
- "The letter stops, and 461 letters that were already sent must be read again." | web/src/store.test.ts:16 | vitest: 462 went out unread, one is the reported one
- "Under **Letters read** type 149 and press **Add to the log**." | web/src/rules.test.ts:76 | vitest: 148 clean reads give "read", 149 give "spot"
- "A letter wrong exactly as often as a 2% limit allows passes one look at 149 reads in 5% of cases." | web/src/rules.test.ts:56 | vitest: the exact chance is 0.049
- "With 30 reads and a look each week, it passes at some time in a year in 18% of cases." | web/src/rules.test.ts:58 | vitest: exact sum over 52 weekly looks, 0.180
- "A deadline in words, such as ten days, is only marked for a look." | web/src/letter.test.ts:71 | vitest: "ten days" against "treinta días" gives a look, not a match
