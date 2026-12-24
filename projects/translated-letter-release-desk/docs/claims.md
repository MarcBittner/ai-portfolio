# Claims in the README and what backs them

- "With the hours given, 526 of 1,720 letters wait." | web/src/store.test.ts:51 | vitest, and read from the page in the running container
- "In the Haitian Creole box, press **Plan the fixed text**: 26 fewer letters wait this week, and more are freed next week." | web/src/store.test.ts:51 | vitest: 526 becomes 500; read from the page
- "The letter stops, and 461 letters that were already sent must be read again." | web/src/store.test.ts:16 | vitest: 462 went out unread, one is the reported one
- "Under **Letters read** type 149 and press **Add to the log**." | web/src/rules.test.ts:50 | vitest: 148 clean reads give "read", 149 give "spot"
