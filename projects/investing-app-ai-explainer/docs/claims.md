# Claims

- "Code sums the transactions in whole cents." | src/investing_explainer/ledger.py:55 | pytest -q
- "A rule list spots advice questions and other rules pick a figure." | src/investing_explainer/guard.py:39 | live: advice refused, fees answered
- "Bank tokens are shown by their last four characters." | src/investing_explainer/api.py:20 | live Account page showed last four characters
- "a request for another customer's transactions for a month returns 404 and is written to the audit log." | src/investing_explainer/api.py:83 | live Safety page
- "The two customers, their banks and all money are invented." | src/investing_explainer/db.py:1 | read seed data

## Run

pytest -q: 26 passed. Try it steps 1, 3, 4 and 5 ran on the live address with a headless browser; step 2's model label and Reject ran there, and the template restore ran against a local copy.

## Not run

- uvicorn on port 8030 and python -m investing_explainer.evaluate were not run as printed here; the live Quality tab showed the gate passing.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
