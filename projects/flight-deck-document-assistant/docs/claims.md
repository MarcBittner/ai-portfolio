# Claims checked

- "The answer is the document's own text by default." | src/flightdocs/agent.py:80 | stub gateway: no citation, [S9], 2500 and NOT IN SOURCES were rejected; "pump off", "means do nothing" and "five hundred" were accepted
- "It can decline to answer." | src/flightdocs/agent.py:65 | baggage allowance and "How fast can I fly?" refused; moon crosswind and "tyre pressure HYD-21" were answered
- "Layout-aware cutting keeps a procedure whole." | src/flightdocs/chunk.py:33 | opened How it reads the documents: 25 layout chunks, one per procedure and table row
- "A spent budget blocks the model call and keeps the passage." | src/flightdocs/budget.py:53 | pressed Replay three times to "stopped", then asked with the box ticked: passage returned, model not called
- "You see a pass or fail line and four retrieval setups side by side." | src/flightdocs/evals.py:10 | pressed Run eval: GATE PASS and four rows
- "28 hand-written questions, 4 of them unanswerable." | src/flightdocs/golden.py:3 | Eval gate page shows 28 golden questions, 24 answerable, 4 not in the documents

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were walked in a browser against the app run locally.
- Docker build and run.

## Pictures

- docs/main.webp and docs/after.webp: pending.

## Unsure

- None.
