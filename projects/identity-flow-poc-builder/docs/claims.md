# Claims

- "The model does not set the verdict." | src/idflow/agent.py:166 | live generate with model: factor totp chosen, verdict READY from checks
- "The model picks only a listed factor." | src/idflow/agent.py:66 | code read of pick_factor
- "The agent gets the overlap." | src/idflow/flow.py:197 | live eval gate: 2000 random requests, 0 violations
- "Defects are found in recorded samples." | src/idflow/health.py:15 | live lender: x2 documents:read
- "Injects six kinds of defect into three customers and reports what was found" | src/idflow/corpus.py:8 | live eval 21 cases
- "Four recorded logins are replayed and nine checks give a verdict." | src/idflow/agent.py:126 | live generate: 4 of 4, nine checks

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
