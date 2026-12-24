# Where the README's numbers come from

Tests run with `npm test` in `web/` unless a line says otherwise.

- "The managers report $1.48M for the quarter." | web/src/rules.test.ts:151 | test: the five managers' quarters add up to 1,484 thousand
- "The record says -$288k." | web/src/rules.test.ts:152 | test: the five record quarters add up to -288 thousand
- "The manager says the 22 tower sites left will cost $200k each." | web/src/rules.test.ts:129 | by hand: 42 - 18 - 4/2 = 22 left; 4,400,000 / 22 = 200,000; same in the test
- "The 7 earned this quarter cost $280k each." | web/src/rules.test.ts:130 | by hand: 20 - 13 = 7 earned; (5,200,000 - 3,240,000) / 7 = 280,000; same in the test
- "The advice turns from stopping to going on." | web/src/rules.ts:190 | by hand: 1 - 90,000 / 540,000 = 83%; pressed in a browser at 50 and at 90
- "The program now stands at -$1.21M for the quarter." | web/src/rules.test.ts:141 | by hand: 16.2M - (8.1M + 6.16M + 2.112M + 0.09M) = -262,000; less 950,000 booked = -1,212,000; same in the test and in a browser
- "Once every item is decided, it gives the text to send." | web/src/note.ts:43 | test: no note with seven items open or with one, a note with none
- "The cost of each unit comes from this quarter when at least 3 units were earned in it, else from the whole job." | web/src/rules.ts:44 | tests with 3 units and with 2 units earned in the quarter
- "In the sample the console work averages $60k a position, but this quarter it cost $48k, so its manager is right to plan $50k." | web/src/rules.test.ts:145 | by hand: 3,360,000 / 56 = 60,000; 1,260,000 / 26 = 48,462; 2,000,000 / 40 = 50,000
- "A gap is raised when it is at least 10% and $50k." | web/src/rules.ts:93 | test: 45,000 passes, 50,000 on 500,000 is raised
- "Work with fewer than 3 units done is marked too early to test, and the manager's figure is taken as it is." | web/src/rules.ts:98 | tests on the test's result and on the forecast note
- "Going on is worth it only when the chance of a signature is above 1 minus stop cost divided by cost to go." | web/src/rules.ts:190 | test: both choices are worth the same at that chance
- "When one of those figures changes, the decision stops counting and the item is open again." | web/src/rules.test.ts:171 | test, and a cost to go changed in a browser. Limit: it follows the figures of that piece of work, not the rest of the program
- "`FAR 52.232-22` asks for one 60 days before cost passes 75% of the money allotted, and `FAR 52.232-7` 30 days before billing passes 85% of the ceiling." | web/src/rules.ts:216 | tests on the due dates of both clauses
