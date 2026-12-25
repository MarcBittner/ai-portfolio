# Claims

- "The model picks from a list." | src/cutover/agent.py:40 | read check(); pytest
- "Code builds the open issues from the objects and keeps only picks that match one, six at most." | src/cutover/agent.py:48 | read check(); live Propose actions showed 2 proposals from 7 issues
- "The words beside a proposal come from the record." | src/cutover/agent.py:46 | live Agent tab: item, holder and fact matched the items table
- "A new request that succeeds, or a reset, discards waiting ones." | src/cutover/api.py:142 | read
- "The model does not apply changes." | src/cutover/api.py:149 | live: proposal showed Approve, applied only after the press
- "Keyword rules cover the common model failures." | src/cutover/agent.py:66 | pytest with LLM_GATEWAY_URL unset
- "Private copies: a cookie gives each visitor their own data, up to 100 visitors, after which the least recently used is dropped." | src/cutover/api.py:33 | read
- "Checks: a row with an unreadable date or an unknown holder, and the older copy of a repeated serial, are held out of the items, and so is a work order with no matching item." | src/cutover/pipeline.py:22 | live Pipeline tab showed three quarantined rows
- "Three reports on the migration snapshot, answered by the spreadsheet rules and by the new objects, with a cause for each difference and a go or no go banner" | src/cutover/parity.py:49 | live walk

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv and ran pytest (7 passed). Try it steps were pressed on the live address.

## Pictures
- pending

## Unsure
- none
