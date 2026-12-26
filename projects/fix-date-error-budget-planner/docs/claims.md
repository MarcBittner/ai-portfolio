# Claims in the README

- "SciPy's solver places the changes so that the fewest points are lost for missed dates." | src/fixplan/plan.py:44 | tests/test_plan.py compares the result with a full search on 12 random weeks
- "The limit: the solver stops after 4 seconds, and the page then says that a better plan may exist." | src/fixplan/plan.py:17 | read; the sample is solved in under 0.1 s
- "The limit: the search stops after about 6 seconds, and longer combinations are not tried." | src/fixplan/options.py:15 | tests/test_options.py sets the limit below zero and the search stops and says so
- "A second routine checks the plan." | src/fixplan/plan.py:135 | tests/test_plan.py gives it a plan with three broken rules and it names each
- "it needs 14 minutes, and 5.3 are left on each of its two change days" | src/fixplan/model.py:157 | by hand: 40.32 minus 8.06 reserve minus 27 used = 5.26
