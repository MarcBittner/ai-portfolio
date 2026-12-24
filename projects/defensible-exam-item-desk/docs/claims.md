# Claims and what was run

- "7 of 17 places have an item you can defend." | tests/test_form.py:68 | pytest; counted by hand in the item list: GB-03, 04, 09, 12, 14, 16, 17 are ready and in the plan
- "2.5 is right without the sigma shift, and 4.0 is right with it." | src/itemdesk/calc.py:86 | by hand: 6,210 DPMO is a tail of 0.00621, z = 2.50 in the normal table, plus 1.5 is 4.0
- "Change **Control** from 4 to 3 under **Items per domain**." | src/itemdesk/main.py:23 | the guided path in Chromium at 1360 and 390 px: 9 of 16 places, 55 minutes
- "Code reads the values in the stem and works out 16 kinds of question, from DPMO and Cpk to error budgets." | src/itemdesk/calc.py:344 | counted the rows of KINDS; each kind has a case in tests/test_calc.py
- "The numbers decide the key, not a model." | src/itemdesk/ai.py:44 | tests/test_ai_and_api.py and tests/test_honest_limits.py; a stand-in model that moved the key was turned down
- "If a number is missing, or the stem holds one the formula has no place for, no answer is judged and a person confirms the key." | src/itemdesk/calc.py:392 | tests/test_honest_limits.py: seven sound items the code cannot work out
- "If the stem does not say sample or population, Cp or Cpk, 28 or 30 days, both readings are worked out." | tests/test_calc.py:53 | pytest
- "Edit the item, and it has to be confirmed again." | tests/test_ai_and_api.py:79 | pytest
- "An integer program finds the fewest minutes that meet the blueprint, and keeps two items apart when one gives away the other." | tests/test_form.py:72 | pytest, which prices every choice of seven from eight items
- "80 items at once, 1,500 characters a field, four options each, one right answer, English." | src/itemdesk/items.py:10 | pytest; 80 items of 1,500 characters from two visitors at once in the container with 192 MB
