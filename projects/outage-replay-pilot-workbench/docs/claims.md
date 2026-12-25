# Claims

- "Code decides which change is the cause." | src/replay/analysis.py:100 | pytest; live Play replay named the change
- "A change is a candidate when a new error pattern appears within five minutes after it, nearby in the service graph, sharing a word with the change other than common words and most service names." | src/replay/analysis.py:20 | read LINK_WINDOW and analyze
- "It can abstain." | src/replay/analysis.py:140 | live marketplace profile abstained
- "It names no cause when the best score is low or a second change scores close." | src/replay/analysis.py:19 | read MIN_SCORE and MARGIN
- "The model's write-up is checked before it shows." | src/replay/narrate.py:92 | pytest; live Write the RCA showed checked text
- "A draft without the causing change, or with a capital-letter id in brackets that it was not given, or a new number that starts with a digit and stands alone, is set aside for the built text." | src/replay/narrate.py:92 | read check(); api.py passes must=change id
- "Missing signals are shown." | src/replay/pilot.py:55 | live Build pilot plan on the marketplace profile
- "Gate: at least 0.95 correct, at least 0.8 for evidence recall and precision, and no wrong cause." | src/replay/evaluate.py:12 | python -m replay.evaluate: PASS
- "It runs on 32 seeded outages." | src/replay/evaluate.py:11 | four scenarios times range(8); table shows 32

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv, ran pytest (27 passed) and the eval. Try it was pressed on the live address.

## Pictures
- pending

## Unsure
- none
