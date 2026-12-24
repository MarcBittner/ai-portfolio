# Claims

- "Code decides." | src/intake/desk.py:52 | pytest passed; live page showed picks chosen by the model and a decision from the rules
- "Training or retention sentences with different values are not averaged." | src/intake/extract.py:116 | live page step 2: contradiction and needs info
- "Known instruction phrasings are left out." | src/intake/extract.py:17 | live page step 2: one line struck through; eval injection recall 1.0
- "The requester cannot be the approver." | src/intake/desk.py:132 | live page: the requester was refused
- "The main steps are chained by hash." | src/intake/desk.py:50 | live page audit log after steps 3 and 4
- "Nothing in the app checks the chain, and adding a request or writing a note is not logged." | src/intake/desk.py:52 | read every log call
- "Four sample requests with their permissions and vendor text" | src/intake/data.py:25 | live page buttons
- "cut to 3000 characters." | src/intake/desk.py:65 | read

## Not run

- None of the five Try it steps: all were walked on the live address with Chromium on 2026-12-24.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
