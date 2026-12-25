# Claims checked

- "Fields under 85 percent block filing." | src/benefits/api.py:99 | live step 1; pytest: filing refused with 409
- "Confidence starts from the documents." | src/benefits/extract.py:59 | live scores matched the rules
- "Some doubts leave a field open." | src/benefits/extract.py:18 | live stale card; "Not required unless over 6 visits" read as not required
- "The model is a second reader." | src/benefits/model.py:39 | pytest; a quote of "Member ID" was accepted for a copay of 99 and lowered the score
- "The reader is scored against a naive one." | src/benefits/evaluate.py:34 | python -m benefits.evaluate: 4 of 7 against 7 of 7
- "the filed list is shared by all visitors" | src/benefits/api.py:18 | read: one list for the process

## Not run

- The git clone line and uvicorn on the run copy. pytest and the evaluation ran.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
