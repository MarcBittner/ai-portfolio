# Claims

- "The model drafts from a fixed list." | src/automate/catalog.py:35 | live page Failed payment: draft rejected, fixed rules answered
- "Some requests are refused before the model sees them." | src/automate/builder.py:10 | live page: refund refused
- "Charges and chart notes wait for a person." | src/automate/engine.py:107 | live page: charge held, then approved
- "A repeat is not sent twice." | src/automate/engine.py:34 | live page: duplicate and crash scenarios
- "how often the rule fires on 200 made-up events, and an estimate of approvals." | src/automate/engine.py:240 | live page
- "Reliability checks: 15 fixed checks on delivery, failure, approval, loops and the draft checker." | src/automate/evals.py:21 | live page: 15 of 15 passed
- "Storage: recent runs are held in memory and are lost on restart." | src/automate/api.py:16 | read api.run

## Not run
- None. Step 5 once answered "That run has expired" in a scripted walk; it did not happen again in five tries.

## Pictures
- Pending: a later script takes docs/main.webp and docs/after.webp from the live address.

## Unsure
- None.
