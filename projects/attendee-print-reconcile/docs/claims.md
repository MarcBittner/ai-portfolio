# Claims

Sentences of the README, where the code backs them, and what was run.

- "67 badges are printed: 8 are now wrong, 4 guests have none, and 5 questions wait." | web/src/sample/sample.test.ts:25 | `npm test`: the names in each pile; 5 reprints and 3 pulls make 8
- "Only the night's changes are left: 2 to print, 1 to reprint, 1 to pull." | web/src/sample/sample.test.ts:44 | `npm test`: Lindqvist and Hale, Moss, Becker
- "The page stops, because 65 printed badges have no row in it, and pulls nothing." | web/src/sample/sample.test.ts:49 | `npm test`; by hand: of the 9 rows in the filtered export only Kim and Raman belong to a printed badge, and 67 less 2 is 65
- "A shared email does not join people." | web/src/engine/plan.test.ts:38 | `npm test`: three guests under one email
- "When more than 3 printed badges, and more than a tenth of them, are missing, nothing is pulled." | web/src/engine/plan.ts:224 | `npm test`: 7 of 12 missing stops the run, 1 of 12 is a question
- "The server has no address that takes a file, and the page's security policy only lets it talk to its own server." | tests/test_main.py:39 | `pytest`: writes are refused on four addresses, and the policy is sent
