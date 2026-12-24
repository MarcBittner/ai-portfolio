# Claims in the README and what backs them

- "It fits in 37 of 48 H100, but 2 products fail a test, 2 are not proven and 4 are not reviewed." | tests/test_planner.py:172 | test_the_numbers_the_readme_walks_through
- "The 4-bit setup holds on all cases together, yet answers in Spanish fall from 90.0% to 82.9%." | tests/test_planner.py:82 | test_overall_score_hides_the_group_that_got_worse; by hand 630/700 and 580/700
- "The weekly cost rises from $37,544 to $40,316, and the note names the products that move." | tests/test_planner.py:172 | same test; pressed in the browser at 1360 and 390 px
- "**Loan document reader** starts and the weekly cost falls to $20,088." | tests/test_planner.py:172 | same test, with the hold of step 3 still on; also in the browser
- "The team asked for 12 GPUs, its own numbers need 4, and it waits because nothing is tested." | web/src/view.test.ts:30 | browser walk of step 5: reference setup shows 4 GPUs, not tested, plan says wait
- "All products" | web/src/Board.tsx:44 | name of a screen, opened in the browser
- "Every setup, its effect on the others, its proof by customer group, the GPU arithmetic, and forms for test results and sign-offs" | web/src/ProductView.tsx:48 | browser: all four setups of Card dispute assistant are listed; a setup with no choice shows its reason in place of an effect
- "A setup without its own result stays out of the plan, and so does one with too few cases." | src/rightsizing/planner.py:156 | test_an_unproven_saving_never_counts_until_its_test_passes; tried removing the results of a live product: no plan, and it is named
- "**The average does not hide a group you test.** Each group is compared with the reference setup." | src/rightsizing/planner.py:134 | test_overall_score_hides_the_group_that_got_worse
- "**The plan is the cheapest of the setups listed.**" | src/rightsizing/planner.py:227 | test_the_plan_is_the_cheapest_of_every_combination; a separate exact search over the sample gave the same $37,544
- "The tests compare six changed reviews with every combination." | tests/test_planner.py:42 | six seeds, each compared by itertools.product
- "If the solver runs out of time, no plan is shown." | src/rightsizing/planner.py:229 | test_a_plan_that_is_not_proven_cheapest_is_not_shown
- "**The reading model is checked, for wrong numbers only.** A number from a pasted request is kept only if its quote is in the message and the quote says that number." | src/rightsizing/intake.py:88 | test_model_numbers_need_their_words
- "In a simulated server, 36 of 40 random products kept both limits, so a load test still has the last word." | tests/test_sizing.py:146 | the test printed kept = 36 of 40
- "The limit is 20 products and 400 KB." | src/rightsizing/main.py:18 | test_bad_files_are_refused_in_words; products are capped in schema.py
- "The server stores nothing, so two visitors do not mix and a restart keeps the review." | src/rightsizing/main.py:111 | 12 requests from two different reviews at once gave two unmixed answers; container restarted, same answer
