# Claims in the README and what backs them

Each line: the sentence, where the code or test is, what was run.

- "The team is 5 engineer-days short by Tue 26 Jan." | tests/test_api.py:26 | pytest; by hand: 11 working days at 0.8 is 8.8 for the senior engineer, 9 at 0.8 is 7.2 for the other, 16 in all; the work is 2 + 2 + 5 + 4 + 5 + 3 = 21
- "Only 2 people can do 6 pieces of that work." | tests/test_api.py:26 | pytest; counted by hand: only two people in src/weekplan/sample.py have AppSec
- "Press the blue Settle button." | web/src/view.test.ts:59 | npm test; its label is "Settle 2 requests and 1 escalation"; pressed in the browser at 1360 and 390 px
- "The page says that this answer comes after the promised day." | tests/test_plan.py:193 | pytest; on the sample: answer Mon 25 Jan, promised Thu 21 Jan
- "Now 3 launches have to move by a week and 1 project pauses." | tests/test_api.py:37 | pytest; walked in the browser
- "The page lists why each way out is closed: 2 refusals, 1 option that does not help, and a red line against a light review." | tests/test_api.py:37 | pytest; walked in the browser
- "The vendor is no longer needed." | tests/test_api.py:54 | pytest; walked in the browser
- "In the sample, a "critical" on a build server is P3 and a "medium" on the card form is P2." | src/weekplan/rules.py:14 | by hand: no data 4 - 1 critical = 3; card data 2 - 1 internet + 1 medium = 2
- "No price allows a light review of card data, a later date for a P1, or a pause of audit evidence." | tests/test_rules.py:42 | pytest; tried to break it: 60 random teams with prices from 1 to 100, no red line was crossed
- "Tests compare it with trying every combination, on small random cases." | tests/test_plan.py:163 | pytest, 40 seeds
- "Limits: 40 pieces of work, 12 people, 8 weeks, 200 KB a request." | src/weekplan/models.py:99 | pytest; 41 pieces and a 300 KB body are refused; two random plans at the full size answered in under 15 seconds in a 256 MB container
