# Claims checked
- "A missing tool adds no evidence." | src/gapdesk/engine.py:42 | read investigate(); ALR-03 with two tools missing went to an analyst
- "A ticket does not offset a strong finding." | src/gapdesk/engine.py:57 | read the branch; replay with the close rule missed ALR-11
- "A finding weighted 4 or more keeps its weight when a ticket matches." | src/gapdesk/engine.py:57 | read the branch
- "The server replays before it ships." | src/gapdesk/api.py:82 | tests/test_app.py ran; compare() blocked the close rule
- "The investigation does not read the analyst's answer." | tests/test_app.py:17 | 8 tests passed
- "The top row shows 11 / 23 correct and 12 handed to an analyst." | src/gapdesk/engine.py:87 | replay() and the live demo
- "The count is now 22 / 23." | src/gapdesk/engine.py:87 | compare() with the four changes: 22 of 23
- "**Alerts:** 23, in four classes." | src/gapdesk/data.py:1 | counted ALERTS
- "a score of 4 or more is malicious" | src/gapdesk/engine.py:31 | literal ESCALATE_AT

## Not run
- Run it: pip install -e and uvicorn not run; tests ran with PYTHONPATH=src in a shared venv.
- Try it steps 4 and 5 in a browser: run through engine calls.

## Pictures
- Pending, added by script.

## Unsure
- None.
