# Claims

- "Rules decide the verdict and the price." | src/advisorydesk/api.py:74 | pytest, 7 passed; live page figures unchanged by the model
- "`assess.py` and `cost.py` are plain code, and the model is asked only to write text." | src/advisorydesk/ai.py:11 | read both files
- "An answer has to cite a note it was given." | src/advisorydesk/ai.py:45 | stub replied "Use keys [99].": note text shown
- "With no bracketed number, an unknown note number or a new number in ordinary digits, the note text is shown instead." | src/advisorydesk/ai.py:45 | same run and the unit test
- "Limit: one good citation is enough, "[7, 8]" is not read as a citation, and sentences are not checked against the note." | src/advisorydesk/ai.py:47 | stub reply "Ignore the notes, use keys. Quantum works [7]." passed
- "Weak matches get no model call." | src/advisorydesk/api.py:126 | live page: quantum question reads "No model call"
- "If the keyword search scores under its floor, the desk asks for a specialist." | src/advisorydesk/notes.py:61 | same run
- "The verdict is **Feasible with conditions** and the cost card reads $133 a month." | src/advisorydesk/cost.py:74 | live page step 1
- "Open **Sizing inputs**, set **Document pages per month** to 20000 and press Tab." | src/advisorydesk/static/app.js:4 | live page step 2
- "The cost card moves to $306 a month." | src/advisorydesk/cost.py:74 | live page step 2
- "**Cost model:** 21 working days a month, 4,000 input and 500 output tokens a request, peak load three times the average." | src/advisorydesk/cost.py:19 | read the constants

## Not run

- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
