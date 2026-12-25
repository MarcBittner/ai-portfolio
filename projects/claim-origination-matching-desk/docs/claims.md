# Claims

- "The verdict is refer, with a score of 7, the authorities and a memo." | src/claimdesk/origination.py:117 | live app, N-01
- "Three claims are eligible and one is locked." | src/claimdesk/matching.py:59 | live app P-1: CL-1, CL-2, CL-3 eligible, CL-4 locked, CL-5 expired
- "Code gives the verdict and the payouts." | src/claimdesk/origination.py:117 | read; eval output
- "The memo gets a few checks." | src/claimdesk/narrate.py:38 | test_bad_model_output_is_rejected
- "The match summary gets a lighter check." | src/claimdesk/narrate.py:87 | live app: a summary put 111.30 on the wrong claim and was shown
- "Consent is checked where data is read." | src/claimdesk/matching.py:23 | live app with Travel receipts unticked
- "A referred case waits for a decision." | src/claimdesk/review.py:53 | test_origin_run_and_decide_flow

## Not run

- The Dockerfile was not built.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
