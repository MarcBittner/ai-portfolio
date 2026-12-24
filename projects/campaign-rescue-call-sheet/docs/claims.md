# Where each claim comes from

- "**The Salt Clock** is reported green with views up 41%, but lands at 71% of its goal." | web/src/sample.ts:14 | By hand: 41,000 + 25,000 + 20,044 + 15,000 + 4,821 = 105,866 of 150,000 = 71%. Read on the page
- "The fix is to move $40,900 to TikTok creators, and the last day to decide is two days after the call." | web/src/advice.test.ts:22 | By hand: 42,000 x 8/7 - 22,000 x 8/25 = 40,960, in steps of $100. Unit test, read on the page
- "It closes $202,722 of the fee gap." | web/src/advice.test.ts:45 | Unit test and browser walk. The Salt Clock's share by hand: 640,000 x 22,657 / 150,000 = $96,671
- "The end of the TikTok creators bar turns red: the work would go live 3 days before the date, too late to help." | web/src/advice.test.ts:51 | Unit test and browser walk
- "The approved plan now closes $106,051." | web/src/advice.test.ts:46 | Unit test and browser walk
- "A new plan closes $159,295, because the freed hours go to **Low Orbit, season 2**." | web/src/advice.test.ts:47 | Unit test and browser walk
- "Shows which team lends, which borrows, and what ten freelance hours would add" | web/src/App.tsx:107 | The plan is computed again with 10 more hours for each team in turn
- "What would be lost by waiting counts in full, and what can wait counts at 25%." | web/src/engine.ts:110 | Unit test: scarce hours go to the window that closes, not to a larger gap that can wait
- "Money moves only between lanes of the same campaign, and booked money stays." | web/src/engine.ts:56 | Moves are built inside one campaign. Unit test: never moves booked money
- "**No client pays for another's rescue.**" | web/src/engine.ts:127 | Tried to break it with an annual fee of 0: the old rule let such a campaign fall below its target. Fixed, with a unit test
- "Unpaid posting is stopped only if the forecast ends no further below its target than before." | web/src/engine.test.ts:168 | Unit tests with a normal fee and with a fee of 0
- "A lane with fewer than 15 results a week cannot receive money, and its forecast uses the average cost of the campaign's proven lanes, if it has any, or its own if that is worse." | web/src/engine.ts:15 | Unit tests with 14 results a week
- "A test checks the answer against a full search on 150 random portfolios of four campaigns." | web/src/engine.test.ts:202 | Unit test
- "Amounts are in steps of $100, the dearest money moving first." | web/src/engine.ts:6 | Unit tests of the amounts moved
- "**Privacy:** the server has no route that accepts data, and the page's security policy blocks it from sending any." | tests/test_main.py:34 | POST answers 405; the policy has connect-src 'none' and form-action 'none'
- "**Your own data:** one row per lane, at most 60 campaigns with 7 lanes each." | web/src/csv.ts:10 | Unit test plans the largest sheet in under 3 seconds
- "A file with errors loads nothing and lists the lines to fix." | web/src/csv.test.ts:26 | Unit tests; browser: empty, junk, binary, 300,000 characters, one bad number
