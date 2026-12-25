# Claims checked

- "A retry finds the alert it already posted." | src/credit_alerts/pipeline.py:81 | live page: crash with keyed posting, resume, 8 alerts, every check passed
- "The crash is placed where it hurts." | src/credit_alerts/pipeline.py:119 | live page: crash with naive posting, resume, 9 alerts, two checks failed
- "The report reads what was stored." | src/credit_alerts/pipeline.py:145 | live page check table after both crash modes
- "Code checks the model's draft." | src/credit_alerts/words.py:54 | ran check_notice on "We froze your file", "we will lock your account" and a number written as words: all passed; "we have frozen your file", "Jordan" and "911" were turned down
- "A missing model does not stop the run." | src/credit_alerts/llm.py:21 | tests/test_gateway_tier.py and the local run with no gateway
- "Counts by outcome and bureau, five checks, and a short on-call brief" | src/credit_alerts/pipeline.py:145 | live report listed five checks

## Not run

- Docker build.
- "Run the eval" and the brief were run after a naive crash on the live page.

## Pictures

- pending: added later by a script.

## Unsure

- none
