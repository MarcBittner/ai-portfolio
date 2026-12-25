# Claims checked

- "A claim column that uses later claims fails a gate." | src/riskdesk/data.py:148 | live demo step 4: first gate Fail, "Uses future claims: visits_around_index"
- "Accuracy alone does not release a model." | src/riskdesk/model.py:92 | live demo steps 3 and 4: six gates listed with measured values
- "The author's name is refused for sign-off and release." | src/riskdesk/desk.py:121 | pytest test_release_needs_three_signoffs_from_someone_else
- "The log entries are chained." | src/riskdesk/desk.py:42 | live demo audit log shows a hash on each entry; no verify function in the code
- "Press the release button for 1.2 and it is refused." | src/riskdesk/desk.py:131 | live demo step 4: "Release refused" naming the leak gate
- "Data: a seeded generator makes 48,000 member records, 12,000 for training and 6,000 for each of six months, with about half a million claim rows." | src/riskdesk/data.py:10 | live demo Models screen: 517,021 claim rows for 48,000 member records
- "Models: 30 percent of the data a candidate is trained on is held out." | src/riskdesk/model.py:54 | read in code, the split is at 0.7

## Not run

- git clone, the venv line, pip install -e and uvicorn: pytest was run in a separate environment; the Try it steps were done on the live demo.

## Pictures

pending

## Unsure

- none
