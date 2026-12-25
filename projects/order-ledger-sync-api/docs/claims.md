# Claims

- "A repeated key does not post twice." | src/olsa/ledger.py:68 | live: second POST returned replayed true, ledger unchanged
- "Retries have a fixed bound." | src/olsa/ledger.py:84 | live: Fail everything gave status failed, attempts 4
- "An order gets four attempts, then is marked failed with no ledger lines, ready to post later." | src/olsa/ledger.py:11 | live, then Post failed orders posted it
- "Money is held in whole cents." | src/olsa/ledger.py:38 | pytest "tax is integer cents, rounded half up"
- "Reconciliation compares totals." | src/olsa/ledger.py:133 | live: corrupt, find drift, repair, find drift clean
- "Visitors of the demo see and change the same data." | src/olsa/api.py:14 | read: one Service for the app

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv and ran pytest. Try it was pressed on the live address.

## Pictures
- pending

## Unsure
- none
