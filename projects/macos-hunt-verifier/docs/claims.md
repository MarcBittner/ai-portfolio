# Claims checked for the README

- "The query runs in a fenced database." | src/huntverify/verify.py:16 | the bad queries in python -m huntverify.verify were refused
- "An SQLite authorizer allows reads of the four log tables and a short list of functions, with a step budget and a cap of 500 rows." | src/huntverify/verify.py:30 | runaway query and whole-table query refused
- "Accuracy is checked on a second day." | src/huntverify/verify.py:8 | evaluate and tests
- "Precision and recall must reach 0.8 on the first day and on one more." | src/huntverify/verify.py:9 | read verify(); rotated-domain query failed recall
- "An alert needs an approval." | src/huntverify/api.py:100 | tests; read approve() and alerts()
- "A query that failed a check cannot be approved, and one with no approval cannot be enabled." | src/huntverify/api.py:102 | tests/test_core.py
- "The alert note's digits are checked." | src/huntverify/agent.py:36 | read invented_values(); tests
- "Timeline: events on one laptop within 30 minutes of the match, from the four sources." | src/huntverify/verify.py:80 | read timeline()
- "Privacy: there is no sign-in." | src/huntverify/api.py:60 | read the routes
- "A model note with a lower-case laptop name such as mac-07, or a run of digits, that is not in the facts is replaced by a template." | src/huntverify/agent.py:36 | second reader with a stub gateway; tests
- "The limit: the number 30 and a wrong statement in words get through." | src/huntverify/agent.py:32 | second reader with a stub gateway

## Not run
- The Try it steps in a browser: button names and messages were read in the page script; tests and the eval command were run.
- Model drafts with a real gateway.
- The uvicorn command itself.
- There is no live demo (scripts/not-live-demos.txt).

## Pictures
- pending

## Unsure
- none
