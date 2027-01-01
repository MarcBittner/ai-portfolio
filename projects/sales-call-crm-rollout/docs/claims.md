# Claims in the README

- "A field writes itself only when the test proves it." | src/callrollout/plan.py:92 | tests/test_plan.py: one error in 40 stays with the rep, limit 5 keeps six fields with the rep
- "A stand-in for a model waits for the rep." | src/callrollout/trial.py:47 | tests/test_api.py: no gateway, dead gateway, useless answers
- "The page takes the errors seen and works out the highest true error rate that still fits them, at 95% confidence." | src/callrollout/plan.py:48 | tests/test_plan.py compares 0 and 1 error in 40 with the formula written out
