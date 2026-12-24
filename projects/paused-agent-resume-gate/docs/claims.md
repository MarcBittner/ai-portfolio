# Claims in the README, and how each was checked

- "Every term is checked." | src/resumegate/policy.py:86 | pytest tests/test_policy.py and the made-up answer in test_model_reads_the_policy_and_a_made_up_answer_is_dropped
- "The first screen says "The worker died with 3 calls in flight"." | tests/test_engine.py:36 | walked in Chromium at 1360 and 390 px
- "Press Show what a plain retry pays: 4 members paid wrong, $64.80 too much." | tests/test_engine.py:47 | 18.00 + 27.90 + 9.00 + 9.90 = 64.80, pytest and the button in Chromium
- "It lists two loads of $27.90." | tests/test_api.py:27 | pytest, and Show till report in Chromium
- "The headline reads "Finished. 6 members credited once each, $194.70"." | tests/test_api.py:27 | 27.90 + 18.00 + 27.90 + 75.00 + 27.90 + 18.00 = 194.70, pytest and the five steps in Chromium
- "It returns four terms with quotes, and has no field for a member, a tool or a payment." | src/resumegate/policy.py:137 | read the prompt and read(); calls are built only by owed() from records
- "An approval covers exact calls." | tests/test_engine.py:103 | changed dues before approving, the old click was refused
- "Billing drops repeats by key for 24 hours, so the same key is sent again." | tests/test_engine.py:89 | pytest, and +6 hours in Chromium moved LC-1057 to a person
