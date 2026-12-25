# Claims

- "Code decides pass or fail." | src/baseline_evidence/evidence.py:64 | read llm.py and api.py: the note is returned to the page and does not feed a result
- "A note is screened for new digits." | src/baseline_evidence/llm.py:67 | tests/test_app.py invented number is rejected
- "A vanished resource is not counted as fixed." | src/baseline_evidence/evidence.py:81 | tests/test_app.py removed resource is not counted as closed
- "An exception never shows as a pass." | src/baseline_evidence/evidence.py:64 | tests and live page: result is excepted
- "An edited evidence record breaks the chain." | src/baseline_evidence/evidence.py:95 | pressed Edit a record, then verify on the live address: broken
- "Runs twelve controls over an AWS and Google Cloud sample" | src/baseline_evidence/controls.py:151 | counted CONTROLS
- "Lists the results of the checks, with a JSON download" | src/baseline_evidence/evidence.py:58 | 20 records on the sample
- "The page shows 11 failed, 9 passed and 2 resources not assessed." | tests/test_app.py:10 | pressed Check the sample plan on the live address

## Not run

- Paste your own on the live address; the API was exercised by tests
- the Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
