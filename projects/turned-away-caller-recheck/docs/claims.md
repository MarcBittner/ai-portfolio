# Claims

Each sentence of the README that needs proof, where the code does it, and what was run.

- "**A turn-down stands only when each reading agrees.**" | src/recheck/judge.py:384 | `pytest -q tests/test_verdicts.py`
- ""In March 2023" is tried as 31 days." | src/recheck/judge.py:223 | `pytest -q -k split_on_the_right_day`: 24 days open, 7 closed
- "Plain rules found 16 of the 17 wrong turn-downs in the test set." | tests/test_api.py:146 | `pytest -q -k score_counts_the_miss`
- "The verdict turns to **Call back**, with 15 days left." | tests/test_verdicts.py:57 | `pytest -q -k recovers_the_vague_fall`: January 12, 2027 less December 28, 2026 is 15 days
- "40 labelled past calls: found, missed and read for nothing" | src/recheck/score.py:4 | `pytest -q -k tally`, and the counts on the Test results page
