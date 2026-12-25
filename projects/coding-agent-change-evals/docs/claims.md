# Claims

- "A model's fix runs in a small interpreter, not in Python's eval." | src/change_evals/safe.py:36 | tests test_hostile_expressions_are_refused passed (33 tests in all)
- "An average does not hide a damaged kind of work." | src/change_evals/compare.py:56 | compare() on trim: two kinds regressed and blocked
- "A higher score alone does not ship a change." | src/change_evals/compare.py:85 | compare() on bigger: pass rate up, verdict HOLD
- "It compares today's setup with itself 40 times: 38 answers are hold and 2 are false blocks." | src/change_evals/compare.py:94 | live page Check the gate
- "Press **Load rules by path and run tests before done** (**SHIP**, with 22% more tokens), then **Remove the protected-path hook** (**BLOCK**, protected files were changed), then **Raise the context budget a little** (**HOLD**)." | src/change_evals/changes.py:8 | live page walk: the three verdicts and "22% more"

## Not run

- Run it was run in a copy of the folder with Python 3.13 (33 tests passed), not 3.11. The Try it steps were walked on the live address, where the model answered from its fallback tier.

## Pictures

Pending.

## Unsure

Nothing.
