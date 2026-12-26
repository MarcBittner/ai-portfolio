# Claims and what backs them

- "A test compares a small week with a search through all its rosters." | tests/test_planner.py:13 | pytest -q tests/test_planner.py -k trying_every
- "**The planner does not mark its own work." | src/nightcover/rules.py:221 | read planner.py: result comes from Week.evaluate
