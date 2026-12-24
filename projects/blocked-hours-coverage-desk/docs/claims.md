# Where each number and strict sentence in the README comes from

- "The page says that your reply target is met and that staff still lost 244 hours." | tests/test_app.py:24 | pytest; the sum of the 105 sample tickets under today's shifts
- "London loses 127 hours a week per 100 staff, and the limit is 40." | src/coverdesk/replay.py:275 | by hand: 121.8 hours / 4 weeks / 24 staff x 100 = 126.9
- "London's gap shrinks from five hours a day to three." | web/src/Strip.tsx:5 | read on the page for Wed 4 Mar before and after the step
- "The page turns green: Each site is inside your limit, for 23,000 a year." | tests/test_app.py:35 | pytest, and the three steps pressed in a browser
- "Limit: a slowed person counts as a third, which is a guess you may not share." | src/coverdesk/tables.py:12 | pytest, test_slowed_counts_a_third
- "In the sample the London gap is five hours in the first week and four after the US clocks move." | tests/test_replay.py:29 | pytest, and both days read on the page
- "After a page the person rests 11 hours and starts later, so the morning loses cover." | tests/test_replay.py:63 | pytest: solved 03:00, back at 14:00
- "A rota of fewer than four people is marked as a broken rule." | tests/test_app.py:42 | pytest with three people and with four
- "When a single ticket gives 60 percent or more of a gain, the step is marked and goes down the list." | src/coverdesk/replay.py:17 | pytest, test_a_gain_that_rests_on_one_ticket
- "The other steps say how many tickets give most of the gain: three for the night line in the sample." | tests/test_app.py:67 | pytest after the first two steps; most means 80 percent: 22 + 13 + 9.3 = 44.3 of 55.2 hours
- "A shift lasts at most 11 hours." | src/coverdesk/tables.py:27 | pytest with a shift of 12 hours
- "Privacy: the server stores no table." | src/coverdesk/main.py:97 | read the code: no file or database is written; after a container restart and a reload the browser sent its own tables again
