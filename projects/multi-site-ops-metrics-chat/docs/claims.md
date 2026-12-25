# Claims

## Sentences

- "27 labelled questions, scored by class with no model" | src/opsmetrics/evaluate.py:7 | ran `python -m opsmetrics.evaluate`: 15, 7 and 5 passed
- "The model fills in a form, not a query." | src/opsmetrics/plan.py:42 | stubbed plans; SQL comes from compile_sql with a params list
- "A plan outside the list is rejected." | src/opsmetrics/plan.py:13 | limit 500 rejected; metric given as a list gave status 500
- "The rules win a disagreement." | src/opsmetrics/ask.py:30 | a production plan for the denial question was not run
- "Some patient and write requests stop before the model." | src/opsmetrics/guard.py:17 | "Which patients missed appointments?" passed the guard
- "Group ratios are total over total." | src/opsmetrics/semantic.py:12 | read the sum over sum expressions; test_ratio_is_sum_over_sum passed

## Not run

- A real model gateway locally: none here. The model steps were run on the live page.

## Pictures

pending

## Unsure

none
