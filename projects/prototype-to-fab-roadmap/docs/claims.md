# Claims in the README

Each line names a sentence, where the code does it, and what was run.

- "4 of 8 items are on track and $441k is at risk." | tests/test_api.py:43 | pytest; a separate simulation with its own random draws gave $443k
- "Now 6 of 8 are on track and $146k is at risk." | tests/test_api.py:43 | pytest, the same changes the button makes
- "Risk rises to $315k." | tests/test_api.py:43 | pytest
- "At the start it put $55k more at risk." | tests/test_api.py:43 | pytest
- "Now it takes $62k away." | tests/test_api.py:43 | pytest
- "The pace comes from a list of finished steps, by hand and with AI." | src/fabroadmap/schedule.py:22 | tests/test_schedule.py, two lucky AI items do not change the pace
- "In the sample AI speeds up C++ work and doubles its review time." | src/fabroadmap/sample/history.txt:2 | averages worked out apart from the code: port 1.30 to 0.84, review 1.10 to 2.30 actual days for each planned day
- "AI is advised for an item only when each sort of step left in it has five finished examples by hand and five with AI." | src/fabroadmap/schedule.py:166 | tests/test_advice.py, AI is not advised without enough finished work
- "Each change is tried in 240 runs of the quarter, and two roadmaps get the same luck, so only the change differs." | src/fabroadmap/schedule.py:39 | tests/test_schedule.py, and the same plan asked twice in tests/test_advice.py
- "On the sample its first two were within 10% of the best pair." | tests/test_advice.py:98 | replayed every pair of changes on the sample, in both orders
- "A model with no validation between prototype and port is refused." | src/fabroadmap/plan.py:106 | tests/test_changes.py, four wrong orders
- "Code is not reviewed by its writer, a model is not validated by its builder, and a protected item is not stopped." | src/fabroadmap/plan.py:120 | tests/test_changes.py, each rule broken on purpose
