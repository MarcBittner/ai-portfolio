# Claims

- "Code decides whether a release is blocked." | src/promotion_check/rules.py:98 | read note.py and app.py: the model output is note text
- "A model note is checked for finding numbers." | src/promotion_check/note.py:21 | tests/test_core.py invented and missing numbers are rejected; the live model note was rejected
- "Expected differences are kept apart from drift." | src/promotion_check/rules.py:134 | compared the clean release on the live address
- "Too many or nested values are refused." | src/promotion_check/rules.py:23 | tests/test_core.py bad config raises
- "Three prepared cases, each with a verdict" | src/promotion_check/scenarios.py:61 | three tabs on the live address

## Not run

- a model note that passed the check: the live model reply was rejected, so acceptance was exercised in tests
- the Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
