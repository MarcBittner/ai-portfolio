# Claims in the README

- "A student who skipped the lesson and picks the longest answer gets 8 of 9 and passes." | web/src/core/check.test.ts:63 | npm test; counted by hand: the key is the longest answer in questions 1 2 3 4 6 7 8 9
- "The longest answer now gets 3.7 of 9 on average." | web/src/actions.test.ts:39 | npm test; added up by hand 1/3+1/4+0+1/4+0+1+1+1/2+1/3; pressed the button in Chromium at 1360 px, the table shows 3.7 of 9
- "Six ways to answer without the lesson, and what each picks on each question" | web/src/core/shortcuts.ts:69 | pressed each of the six in the table
