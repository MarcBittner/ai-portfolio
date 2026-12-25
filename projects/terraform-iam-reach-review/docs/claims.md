# Claims

- "Code decides the verdict, and the model is only asked to word the comment." | src/iamreach/review.py:75 | live demo: verdict shown before any model call
- "Model text that fails a set of checks against the findings is dropped." | src/iamreach/narrate.py:39 | read valid(); pytest
- "The sample review with a refused read is answered Cannot verify, not Pass." | src/iamreach/review.py:75 | live demo PR #490: Cannot verify
- "Approval of a blocked or unverified review is refused by the server." | src/iamreach/api.py:119 | read approve(); pytest test_api

## Not run

None of the Try it steps.

## Pictures

Pending.

## Unsure

Nothing.
