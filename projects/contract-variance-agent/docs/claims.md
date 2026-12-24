# Claims

- "Code works out the dollars." | src/variance/agent.py:52 | live investigation: expected $57,500 matched the pricing in code
- "Code picks the rate and multiplies by quantity, while the model reads clauses and drafts memos." | src/variance/agent.py:52 | read assess() and investigate()
- "The limit: the memo check compares only dollar amounts, so a made-up percentage can pass." | src/variance/agent.py:130 | stub memo with "50 percent" was accepted as the model's text
- "A model's reading is checked against the clause." | src/variance/extract.py:71 | live model arm: 6 of 6 accepted after the check
- "The check looks for the reply's dollar amount in the clause text." | src/variance/extract.py:80 | read grounded(); test_variance.py runs the rejections
- "The limit: the match is loose, so a wrong amount or day can pass." | src/variance/extract.py:92 | grounded() accepted a date on day 28 for a clause that says first day
- "An unread rate clause stops the claim in the queue." | src/variance/agent.py:47 | queue showed lines with unread clauses as needs_reading
- "The line is marked unread for a person to check." | src/variance/agent.py:50 | GET /api/queue
- "The limit: an unread exception clause stops only lines flagged for that special case." | src/variance/agent.py:47 | read the blocking list
- "Design steps are measured." | src/variance/evals.py:45 | python -m variance.evals printed all three arms, gate pass
- "Three versions run on the same 40 synthetic health systems, with a 95% interval on each gain." | src/variance/evals.py:45 | python -m variance.evals
- "Compares three ways of assessing on synthetic data" | src/variance/agent.py:9 | ARMS has A, B and C
- "a loss found only through a model's reading cannot be approved." | src/variance/api.py:88 | stub model: investigate showed a loss, POST /api/decide answered 409
- "`data.py` builds 96 lines from a fixed seed." | src/variance/api.py:12 | live totals: 25 of 96 lines

## Not run
- `uvicorn variance.api:app` was not started; the app was driven with the test client and a stub model locally, and Try it on the live demo.
- Python 3.13 was used, not 3.11. pytest: 7 passed.
- No local run against a real model gateway.

## Pictures
- pending (a script adds them later)

## Unsure
- none
