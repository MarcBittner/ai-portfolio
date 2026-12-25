# Claims

- "The model picks fixes, code edits the lines." | src/plugsec/domain.py:104 | live page: model returned fix names, output built by code
- "It returns a line number and a fix name from a fixed list of seven." | src/plugsec/domain.py:14 | code read
- "Silencing is blocked." | src/plugsec/domain.py:167 | live page risky change showed "no silencing" FAIL
- "A proposed fix that adds a `# nosec` comment or deletes a flagged line fails a check." | src/plugsec/domain.py:167 | live page risky change; evaluation case "deleting the vulnerable line"
- "A `# nosec` already in the submitted code does make the scanner skip that line." | src/plugsec/domain.py:85 | code read
- "The model gets at most two tries." | src/plugsec/kit.py:65 | pytest test_model_answer_is_validated; code read
- "A change shown as blocked cannot be approved." | src/plugsec/api.py:91 | live page: approving the risky change returned "blocked changes cannot be approved"
- "A fix is checked against the other lines." | src/plugsec/domain.py:183 | live page check "other lines are byte-identical"
- "Three sample changes, editable." | src/plugsec/domain.py:77 | code read; live page listed three samples
- "Five regular expressions" | src/plugsec/domain.py:29 | code read
- "the last 200 proposals are held in memory and lost on restart." | src/plugsec/api.py:37 | code read

- "Text past 3,000 characters is cut, then more than 40 lines are refused" | src/plugsec/common.py:15 | code read; domain.py:77

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
