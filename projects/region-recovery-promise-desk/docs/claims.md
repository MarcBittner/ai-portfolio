# Claims in the README and what was run

- "The headline says that 0 of 6 recovery promises hold." | tests/test_api.py:20 | test_first_view_of_the_sample; walked in the container. By hand for the Dispatch board: 30 min to decide + 290 min restore + 10 min start + 10 min DNS = 340 min = 5 h 40 min, promised 4 h. Data: 24 h between backups + 70 min copy = 25 h 10 min, allowed 15 min
- "With 4 engineer-days, four changes keep 3 of 6 promises, and no data is gone for good." | tests/test_api.py:30 | test_four_days_then_five_then_written; walked in the container. By hand: 1.5 + 0.25 + 1 + 1 = 3.75 days
- "Now 6 of 6 hold." | tests/test_api.py:30 | the same test; walked. By hand: 1.5 + 1 + 1 + 1 + 0.5 = 5 days and 1120 + 28 + 48 + 0 + 1 = 1197 dollars
- "Open the 7 changes not funded: the small cluster in us-east-2 is among them, because it keeps no further promise." | tests/test_api.py:30 | the same test for the cluster; the 7 were counted on the page: 12 ready-made changes less 5 funded
- "You get a diff, and the changed files are read again: 6 of 6, as planned." | tests/test_api.py:30 | the same test; walked in the container
- "5 of 6 hold." | tests/test_fixes.py:193 | test_a_tighter_promise_changes_what_to_fund; walked in the container. By hand: 30 min to decide + 75 min cluster + 10 min start + 10 min DNS = 125 min, promised 2 h
- "Doubt is not called safe, for the resources named under Technical details." | tests/test_doubt.py:18 | broken first: a copy behind a count, a store address inside a secret, a missing ConfigMap and a missing service were all reported as Kept. Each is now a test in this file
- "A step needs a person for its first 10 minutes, or throughout if it is handwork." | src/promisedesk/schedule.py:14 | tests/test_schedule.py, schedules worked out on paper
- "Saving data comes before contract value, among the ready-made changes." | src/promisedesk/planner.py:25 | test_saving_data_comes_before_contract_value
- "The tests write a change, read the files again and compare the facts, for each change and each pair that fits together." | tests/test_fixes.py:62 | test_each_change_reads_back_as_predicted, 12 changes, and test_pairs_of_changes_read_back_as_predicted
- "150,000 characters in each file and 60 workloads." | src/promisedesk/main.py:22 | test_requests_that_are_too_large_are_refused; the 60 is MOST_WORKLOADS in kube.py, and a file with 60 workloads was planned in the container
- "Small estates have every combination measured." | src/promisedesk/planner.py:55 | the sample: 1,536 combinations; test_the_search_for_large_estates_agrees_with_trying_everything
