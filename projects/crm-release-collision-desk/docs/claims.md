# Claims

Sentences of the README, where the code backs them, and what was run.

- "renaming a stage stops the renewal letter for 20 clients, and no error is shown" | tests/test_release.py:36 | `pytest`; by hand: 16 renewals become Quoted next week, and 4 are Quoted without a letter and get edited
- "Two automations set the same priority back and forth." | tests/test_release.py:73 | `pytest`: the 10 renewals from $40,000 to $49,999 never settle when CR-105 goes alone
- "Three changes stay in, with two small file fixes." | tests/test_release.py:97 | `pytest`; by hand: Ines 2 + 1 + 1.5 = 4.5 hours, Tobias 2.5
- "Tobias would need 5.5 hours and has 5." | tests/test_release.py:100 | `pytest`; by hand: 2 + 1 for the merge + 2.5
- "A fourth change goes in, with the two versions of one flow combined." | tests/test_release.py:103 | `pytest`, with 6 hours for Tobias
- "A loop is called after 8 rounds." | src/releasedesk/simulate.py:6 | read; the loop in the sample stops at this limit, `pytest` test_two_automations_that_disagree_never_settle
