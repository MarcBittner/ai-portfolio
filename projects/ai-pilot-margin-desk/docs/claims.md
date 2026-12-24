# Claims

Sentences of the README, where the code backs them, and what was run.

- "The ad studio claims $4.2M." | src/margindesk/sample.py:29 | by hand: 12,000,000 x 1,305 / 410,000 x 1.9 x $58 = 4.209M; the step pressed in a browser
- "Win-back moves to Scale now." | tests/test_api.py:58 | `pytest`, test_the_guided_path; the step pressed in a browser
- "The stock forecast enters the plan and another pilot leaves it." | tests/test_api.py:63 | `pytest`; the step pressed in a browser, after the win-back pilot was added
- "Code decides, the model only copies numbers." | tests/test_notes.py:105 | `pytest`: a decision key in the model's answer is dropped
- "A number needs the note's own words." | src/margindesk/notes.py:144 | `pytest`: an invented quote and an invented number are refused
- "Without a random comparison, a claim counts zero." | tests/test_engine.py:46 | `pytest`: no group, and one period against another
- "Hours are money only where a budget is cut." | tests/test_engine.py:122 | `pytest`: 4,000 hours worth $120,000 count as the $50,000 that is cut
- "The cancel-save agent: from a claim of $3.2M to $41K" | src/margindesk/engine.py:170 | by hand: 46,000 x (0.0703 x 3.2 x $35.88 - $6) = $95.9K a year, x 46/52 less $31.8K and $12K = $41K
- "a 1% limit needs 268 results with none bad." | tests/test_engine.py:147 | `pytest`; by hand 1.645^2 / (n + 1.645^2) <= 0.01 gives n >= 267.9
- "The server keeps no copy." | src/margindesk/main.py:120 | read: no handler writes to a file or a global; only call times are kept, for the hourly limit
- "The desk then gives a test size and the gain it is meant for." | tests/test_engine.py:101 | `pytest`; by hand 2 x 0.115 x 0.885 x (2.487 / 0.00883)^2 = 16,130 in each group
- "A customer won in that year counts with 12 months of orders, so part of the money comes later." | src/margindesk/engine.py:112 | read: a success is worth its orders of the next 12 months, whenever in the year it happens
