# Claims

Sentences of the README, where the code backs them, and what was run.

- "6 can go before the freeze, 5 wait, and waiting costs $98,200." | tests/test_advice.py:66 | by hand: 9,000 + 40,000 + 10 x 2,400 + 22,000 + 2,400 + 800 = 98,200; `pytest`; the step pressed in a browser
- "It moves to Tuesday, and the cost of waiting falls to $36,600." | tests/test_api.py:28 | by hand: 98,200 - 64,000 + 2,400 = 36,600; `pytest`, test_the_guided_path; the step pressed in a browser
- "The next step gets the revenue change in, but takes 6 hours of incident work off the senior developer and pushes out the allocation job." | tests/test_advice.py:101 | by hand: 12 h free - 10 h used leaves 2, the rebuild needs 8; `pytest`; the step pressed in a browser
- "A test compares the two on 2,000 random queues of up to five transports, against each possible plan." | tests/test_engine.py:120 | `pytest`; it fails when a rule of the planner is taken out
- "The replay knows none of them." | src/transportdesk/engine.py:181 | read: simulate() uses release times, objects and windows, and does not call follows() or blockers()
- "The server plans it and keeps no copy." | src/transportdesk/main.py:98 | read: no handler writes to a file or a global
- "A planned step is not a done one: the badge then says "if tested", "if approved" or "if released again"." | tests/test_advice.py:37 | `pytest`, both tests on a planned approval and a planned new release; the badges read in a browser
