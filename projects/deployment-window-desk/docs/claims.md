# Where the README's figures come from

- "At 21:30 the database script fails on two loans with one number." | tests/test_night.py:39 | pytest: 21:00 plus 2 + 5 + 12 + 3 + 8 minutes
- "The rest runs, the checks pass, and the night ends at 22:28." | tests/test_night.py:63 | pytest: 21:50 plus 8 + 7 + 10 + 10 + 3 minutes
- "The answer comes at 21:50, before the last time to roll back at 22:07." | tests/test_night.py:48 | pytest: 23:00 less 35 + 10 + 5 + 3 minutes; 21:30 plus 20
- "The advice warned you: after 22:07 a new failure could not be undone inside the window." | tests/test_night.py:203 | pytest: advice after the answer of the DBA
