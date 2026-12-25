# Claims

- "A release needs all five checks to pass." | src/releasedesk/gate.py:46 | live page: release after five passes; pytest refused release
- "The server runs the gate again before releasing." | src/releasedesk/api.py:86 | pytest test_blocked_release_is_refused_by_the_api
- "The checks are plain code, not a second model." | src/releasedesk/gate.py:26 | read grade() and run()
- "The tool server cannot release." | src/releasedesk/api.py:116 | read TOOLS and the mcp handler
- "Accuracy needs at least 90 percent of the test cases." | src/releasedesk/gate.py:5 | live page, at least 90%
- "Two read-only tools for other AI programs at `/mcp`" | src/releasedesk/api.py:116 | pytest test_mcp_lists_and_calls_tools
- "Set **Requests per month** to 500000 and run the gate again: the cost is over budget." | src/releasedesk/gate.py:41 | live page: $2,120 against a $1,500 budget

## Not run

- All five Try it steps were run on the live address. `pip install`, `pytest` and `python -m releasedesk` were run in a fresh copy.

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
