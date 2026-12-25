# Claims and where they are checked

- "The 240 accounts, with search and a route filter" | src/triagedesk/book.py:30 | build(count=240)
- "Signals and reason, plus a draft and action buttons where they apply" | src/triagedesk/static/app.js:89 | live page, account panel
- "Drag **Human hours this week** to 40. "A person takes" goes from 9 to 18 and "Waiting for hours" drops from 38 to 29." | src/triagedesk/triage.py:85 | live page: 9 to 18, 38 to 29
- "Routing is rules with a written reason." | src/triagedesk/triage.py:51 | read triage()
- "The hours are the budget." | src/triagedesk/triage.py:85 | pytest hours budget; live slider
- "A model draft is checked." | src/triagedesk/drafts.py:26 | read problems(); pytest draft check
- "Team wording stays apart." | src/triagedesk/triage.py:32 | the sponsor signal has no say text
- "queuing a theme leaves out accounts routed to a person" | src/triagedesk/api.py:101 | live first theme: 17 accounts, queued for 14

## Run
pytest -q 12 passed, ruff passed. Try it steps walked on the live address with Chromium.

## Not run
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.
- `python -m triagedesk` was not started locally; the steps were walked on the live address.

## Pictures
pending

## Unsure
none
