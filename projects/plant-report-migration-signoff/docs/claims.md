# Claims

- "The model is handed facts the code wrote." | src/signoff/note.py:45 | read draft(): the prompt is template(state); pressed Draft status note on the live address
- "A draft that leaves out a report name is thrown away." | src/signoff/note.py:28 | tests/test_signoff.py with a stub draft "All fine": template returned
- "A draft must also contain "old report" when the facts say to keep using it." | src/signoff/note.py:34 | stub drafts with and without the words
- "The server refuses an early sign-off." | src/signoff/engine.py:175 | pressed Sign off on the live address after a reset: "Not signed: 9 figures still differ from the old report."
- "A fix that breaks a right line is refused." | src/signoff/engine.py:141 | pressed Merge on the 5 hour shift on the live address: refused, 3 lines in Brno and Toledo
- "The app is one screen." | src/signoff/static/index.html:1 | walked the live address

## Not run

- Calling a real gateway from a local run; the live address showed a note written by a small fallback model.
- python3 -m venv and pip install as printed: this machine has no ensurepip, so uv made the environment and installed; pytest and uvicorn ran as printed.

## Pictures

Pending, added by script.

## Unsure

None.
