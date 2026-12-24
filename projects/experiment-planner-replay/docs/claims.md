# Where the README's sentences and numbers come from

- "The agents reach 28% in week 5." | tests/test_api.py:35 | pytest, and played on the page
- "The team did in week 11, and random order needs 5.2 weeks on average." | tests/test_api.py:35 | pytest; by hand: 3 of the 90 open runs reach the target, exact mean 5.22 weeks; the formula is checked by hand in test_chance_by_hand
- "The agents now need 2 weeks." | tests/test_api.py:42 | pytest, and played on the page
- "Press **Score all four campaigns**. The agents save weeks in one campaign and cost weeks in another." | tests/test_api.py:44 | pytest; means of eight starts, Front electrode 3.5 with agents and 5.0 without, Buffer layer growth 4.25 and 3.25; difference and standard error for Front by hand: 1.5 and 0.6
- "The lab's own runs speak against them, so both claims are dropped." | tests/test_api.py:47 | pytest, and played on the page
- "A test turns the hidden results upside down, and the plan stays the same." | tests/test_replay.py:39 | pytest
- "The reviewer can drop more claims, but does not bring one back." | tests/test_api.py:92 | pytest with a stand-in model
- "Two of the six runs a week ignore the claims, and the pull of a claim fades each week." | tests/test_replay.py:171 | pytest, with test_a_claim_steers_early_and_hardly_later
- "So random order beats the team in the four samples, and a planner has to beat random order." | tests/test_api.py:41 | pytest
- "After a failed call the rules work alone for a minute." | tests/test_api.py:113 | pytest, and a replay against an address that takes the call and does not answer: 25 seconds for the first week, none after that
- "**Data:** four campaigns of 96 runs, six a week." | tests/test_api.py:41 | pytest
- "**Score:** a difference counts when it is more than two standard errors over the eight starts." | web/src/view.ts:68 | Vitest, compares start by start
