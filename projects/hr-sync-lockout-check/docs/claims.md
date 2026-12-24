# Claims in the README and how each was checked

- "The first sync would lock out 11 accounts still in use." | tests/test_rules.py:30 | pytest -q, and a browser walk against the container at 1360 and 390 px
- "The number falls to 8, but Priya Nair is new on the list: her account carries a leaver's employee number." | tests/test_rules.py:42 | pytest -q, and the browser walk
- "The lost change had already happened, so it is not sent again." | tests/test_run.py:39 | pytest -q, and the browser walk
- "All 11 changes are read back." | tests/test_run.py:27 | pytest -q, and the browser walk, which shows the 11 rows
- "The brake holds: 9 accounts would close, 8 of them only because the Support rows are gone." | tests/test_run.py:87 | pytest -q, and the browser walk
- "A quote must be in the ticket, word for word." | tests/test_tickets.py:59 | pytest -q, and a stand-in gateway beside the container: one good answer used, one wrong date dropped
- "Namesakes are both shown." | tests/test_rules.py:117 | pytest -q
- "On random companies, a run with all doubts held must finish, survive a silence, and leave no change over." | tests/test_random.py:32 | pytest -q
- "An account that contradictory HR rows would close is left alone and named." | tests/test_run.py:168 | failed before the fix, then pytest -q, and an own HR file with an old row loaded in the browser
- "So is a kept account whose owner has left." | tests/test_run.py:195 | failed before the fix, then pytest -q

## Two numbers worked out by hand

- 11 lockouts with work email and "Close it": 4 accounts whose address differs from HR (Ferreira, Pike, Aydin, Rossi), Lindqvist, Brandt (old row wins), Castillo (contract over), and 4 with nobody in HR but a sign-in within 30 days (Malhotra, Weiss, Meeting Rooms, Expenses Export). 4 + 1 + 1 + 1 + 4 = 11.
- 8 with number first: the 4 differing addresses are found by number, and Nair is lost because the account carries E1031. 11 - 4 + 1 = 8.
