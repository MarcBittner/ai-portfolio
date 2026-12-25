# Claims checked

- "Code writes the explanations." | src/explaintrace/trust.py:90 | read; live loan officer view
- "The borrower gets a plain view." | src/explaintrace/trust.py:79 | live step 1; pytest over the cases
- "The audit view shows a plain edit." | src/explaintrace/trust.py:64 | live step 2 failed at record 2; a log with the last record cut off verified
- "A release gate checks the trace." | src/explaintrace/trust.py:168 | python -m explaintrace: current SHIP, three BLOCKED
- "A model may reword the borrower message." | src/explaintrace/llm.py:45 | live bad replies rejected; "You will definitely get the loan" passed validate
- "The current release ships and the three changes are blocked." | src/explaintrace/trust.py:168 | live step 5 and the command line

## Not run

- The git clone line and uvicorn on the run copy. pytest and the gate command ran.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
