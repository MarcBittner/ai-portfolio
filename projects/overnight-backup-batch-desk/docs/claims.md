# Claims

- "A quoted line has to be in the log." | src/nightdesk/ai.py:64 | pytest model checks; live Read the log with AI quoted a log line
- "The model does not run steps." | src/nightdesk/engine.py:45 | pytest rerun rules
- "New figures sink a draft." | src/nightdesk/ai.py:84 | pytest model checks
- "It works without a model." | src/nightdesk/ai.py:66 | pytest with no gateway
- "the chain now ends at 04:20, with 10 minutes to spare" | tests/test_desk.py:19 | live walk: forecast end 04:20
- "Tonight's 42 backup jobs, failed ones first" | src/nightdesk/data.py:104 | pytest, test_report_counts_restarts
- "Clock: it moves only when a step or escalation is done." | src/nightdesk/engine.py:62 | read
- "clear the other alerts first and the batch misses 04:30" | tests/test_desk.py:1 | pytest test_working_other_alerts_first_misses_the_batch_deadline
- "Limits on the model: 30 calls per visitor and 600 a day; after that the rules and the template answer." | src/nightdesk/api.py:14 | read model_allowed

## Not run
- `python3 -m venv .venv` and the last Run it line: the writing machine's Python has no venv pip support; installed with uv and ran pytest (12 passed). Try it steps 1 to 5 were pressed on the live address; Reset shift was pressed first.

## Pictures
- pending

## Unsure
- none
