# Claims

- "The model gets marker results, not the chart." | src/labdesk/ai.py:17 | read request_text; live page listed what was sent
- "A draft is checked by code." | src/labdesk/ai.py:23 | ran problem() on three drafts: a new number was refused, "tablets of medicine" passed
- "The server enforces sign-off." | src/labdesk/api.py:162 | live page: send before the phone tick was refused; pytest 9 passed
- "Automatic filing needs two matches." | src/labdesk/rules.py:25 | live page: one of four files held for birth date
- "filing a held result by hand checks the record number alone." | src/labdesk/api.py:121 | local run: filed L2-5403 to patient 3 although birth dates differ
- "Share told within 48 hours against a 90% goal" | src/labdesk/rules.py:6 | live page figures
- "An open result already past 48 hours counts as a miss." | src/labdesk/rules.py:48 | read stats()
- "range changes, resets and received files are not written to it, although the page says every change is." | src/labdesk/api.py:177 | read set_range, reset, receive: no log call

## Not run

- `docker build` was not run. The app was run from the commands with PostgreSQL 16 and Node 20; `pip install` was run as `uv pip install`.

## Pictures

Pending.

## Unsure

None.
