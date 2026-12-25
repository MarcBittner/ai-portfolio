# Claims

- "The row test judges the phone draft." | src/convdesk/verify.py:96 | REGEXP_REPLACE that removes non-digits and one that removes hyphens and spaces both passed on four rows; test_draft_goes_through_the_row_test
- "Sign-off runs the test again on the server." | src/convdesk/api.py:96 | test_draft_goes_through_the_row_test: a wrong draft got 409
- "The library rules are shown to be needed." | tests/test_desk.py:26 | pytest passed
- "Press **Run row test**. The rows differ: a missing middle name turns the whole full name into NULL." | src/convdesk/data.py:13 | pressed it: Ben Ito, Park and Eli Vance differ
- "Set **Engineers** to 4: the May milestone is missed." | src/convdesk/plan.py:14 | May missed by 53 hours, June made
- "Set Engineers to 4: the May milestone is missed." | src/convdesk/plan.py:14 | May missed by 53 hours, June made
- "a plain sum at 30 hours per engineer per week from 4 January 2027." | src/convdesk/plan.py:11 | read START and per_week
- "Build hours per pipeline are none once the rules its pattern needs are ticked and 6 until then, 3 for a drafted function and 14 for custom code, plus review hours." | src/convdesk/plan.py:47 | read forecast()


- "The limit: the phone pattern has four rows, so a draft that passes on them may still be wrong on other values." | src/convdesk/data.py:26 | a regex draft and a REPLACE draft both passed on four rows

## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy.
- With a real model: none was available. The draft in step 4 was typed.

## Pictures

- `main.webp` and `after.webp` are pending. The pictures under older names are no longer linked.

## Unsure

- That the live address serves this code.
