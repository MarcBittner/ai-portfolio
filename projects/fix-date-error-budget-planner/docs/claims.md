# Claims in the README

- "The page says that 3 of 9 dates will be missed." | src/fixplan/plan.py:196 | pressed in Chromium; tests/test_options.py expects the same three fixes in any week
- "it needs 14 minutes, and 5.3 are left on each of its two change days" | src/fixplan/model.py:159 | by hand: 40.32 minus 8.06 reserve minus 27 used = 5.26
- "The fix makes its date, and 2 of 9 remain." | src/fixplan/options.py:101 | pressed in Chromium after the step above
- "The promised change misses its date, and the page says that no step saves it." | src/fixplan/options.py:91 | pressed in Chromium; by hand: 20.16 minus 5 and 4 used minus 11 planned = 0.16 left, and 3 are needed
- "SciPy's solver places the changes so that the fewest points are lost for missed dates." | src/fixplan/plan.py:123 | tests/test_plan.py compares the result with a full search on 12 random weeks
- "The limit: the solver stops after 4 seconds, and the page then says that a better plan may exist." | src/fixplan/plan.py:17 | read; the sample is solved in about 0.1 s in the container with half a core
- "When no single step works, one more calculation tells whether a mix could, and then pairs are tried." | src/fixplan/options.py:91 | tests/test_options.py runs 40 random weeks with and without that calculation and gets the same steps
- "The limit: the search stops after about 6 seconds and says so, and it does not list mixes of three or more." | src/fixplan/options.py:15 | five searches at once on 40 changes in the container: the four that were cut answered in 6.6 to 7.3 s
- "A second routine checks the plan." | src/fixplan/plan.py:139 | tests/test_plan.py gives it a plan with three broken rules and it names each
- "so visitors do not see each other and a restart of the server does not lose your week" | web/src/App.tsx:60 | two browsers at once; the container stopped and started with a changed week open
