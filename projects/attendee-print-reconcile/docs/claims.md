# Claims

Sentences of the README, where the code backs them, and what was run.

- "67 badges are printed: 8 are now wrong, 4 guests have none, and 5 questions wait." | web/src/sample/sample.test.ts:26 | `npm test`: the names in each pile; 5 reprints and 3 pulls make 8
- "Only the night's changes are left: 2 to print, 1 to reprint, 1 to pull." | web/src/sample/sample.test.ts:47 | `npm test`: Lindqvist and Hale, Moyle, Becker
- "The page stops, because 65 printed badges have no row in it, and pulls nothing." | web/src/sample/sample.test.ts:53 | `npm test`; by hand: of the 9 rows in the filtered export only Kim and Raman belong to a printed badge, and 67 less 2 is 65
- "A shared email does not join people." | web/src/engine/plan.test.ts:38 | `npm test`: three guests under one email
- "When more than 3 printed badges, and more than a tenth of them, are missing, nothing is pulled." | web/src/engine/plan.ts:247 | `npm test`: 7 of 12 missing stops the run, 1 of 12 is a question
- "The server has no address that takes a file, and the page's security policy only lets it talk to its own server." | tests/test_main.py:39 | `pytest`: writes are refused on four addresses, and the policy is sent
- "A lookup on the confirmation number does better and misses one, Dan Kim, who registered twice." | web/src/sample/sample.test.ts:34 | `npm test`; by hand: R4270 has no badge and is printed, R4131 is still accepted and keeps badge 030, so two badges
- "Every row is accounted for" | web/src/engine/plan.test.ts:227 | `npm test`: 150 random mixes, the counts add up to the rows; by hand for Monday: 63 + 1 + 4 + 2 + 7 = 77 and 54 + 5 + 3 + 5 = 67
- "Another feeds 150 random mixes of rows through the rules: each row lands in one place, and a finished run leaves nothing to print or pull unless it raises a new question." | web/src/engine/plan.test.ts:230 | `npm test`
- "A test fails when three files that long take over 10 seconds." | web/src/limits.test.ts:21 | `npm test`: about 1 second on the review machine
