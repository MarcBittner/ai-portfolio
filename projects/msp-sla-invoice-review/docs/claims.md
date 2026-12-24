# README claims and what was run

- "By the contract's clock it is 89.5%, so the advice is to pay $16,086.30 of $19,523.00." | tests/test_api.py:44 | `pytest -q`. Added up outside the app from the sample files: 139 people x $95, 138 devices x $14, $850 and $420 make $16,407. 8 hours x $165 make $1,320. Less 10% of $16,407 that is $16,086.30
- "The ticket is now met, the service level is 90.2%, and the credit falls from $1,640.70 to $820.35." | tests/test_api.py:54 | `pytest -q`, and the button pressed in Chromium at 390 and 1360 px
- "The dispute period is over, so the advice is to pay in full and claim $3,436.70 on the next invoice." | tests/test_api.py:77 | `pytest -q`, and the date typed in Chromium
- "Every ticket where report and contract disagree, and why" | src/slareview/review.py:96 | 400 random histories: a changed result has a finding to show, `pytest -q`.
- "Any other open status keeps the clock running." | tests/test_tickets.py:83 | `pytest -q`, also with an invented status, Parked, in the random histories
- "It cannot judge the evidence itself." | src/slareview/review.py:129 | read: the order uses the time over target, not the note
- "Files may total 4 MB, with up to 3,000 tickets." | src/slareview/files.py:10 | `pytest -q` sends one byte too many and gets 413
