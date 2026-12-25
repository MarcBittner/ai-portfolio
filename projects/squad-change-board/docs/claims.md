# Claims

- "The server holds the move rules." | src/squadboard/board.py:94 | POST /api/items/5/move to review from backlog returned "Move one column at a time"
- "A removal waits for what depends on it." | src/squadboard/board.py:70 | moved the SMS removal before and after putting a digest removal in Review
- "Bug fixes, new features and redesigns cannot reach Review without a test name." | src/squadboard/board.py:107 | read; pytest (10 passed)
- "Work needs a named test before review." | src/squadboard/board.py:107 | read add_test and TestIn
- "The forecast averages earlier days." | src/squadboard/board.py:131 | read velocity(); shipped one card twice by API, today counted 4 for a 2 point card
- "The page offers no backward button, though the API allows the move." | src/squadboard/board.py:100 | read App.jsx; moved a shipped card back by API

## Not run
- Live address: none answers (404), so each step was run on a local server with headless Chromium.
- Docker build.

## Pictures
pending

## Unsure
none
