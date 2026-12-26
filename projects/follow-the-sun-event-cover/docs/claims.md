# Claims and what backs them

- "A test compares a small week with a search through all its rosters." | tests/test_planner.py:13 | pytest -q tests/test_planner.py -k trying_every
- "**The planner does not mark its own work.**" | src/nightcover/rules.py:221 | read planner.py: result comes from Week.evaluate
- "With the roster, 1 of 11 event incidents is fixed before the event ends." | tests/test_api.py:94 | pytest -q tests/test_api.py -k closers_and_replay
- "With the plan it is 9." | tests/test_api.py:94 | pytest -q tests/test_api.py -k closers_and_replay
- "Last month's 16 incidents run through the old roster and through the plan." | src/nightcover/sample.py:51 | counted the rows, and pressed Replay the incidents
- "The server makes one plan at a time, so a second visitor waits." | src/nightcover/main.py:23 | pytest -q tests/test_api.py -k share_one_thread
