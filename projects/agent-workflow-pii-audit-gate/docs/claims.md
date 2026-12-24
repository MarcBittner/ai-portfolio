# Claims

- "A model answer is accepted only when its lists and verdict match the rules." | src/gate/domain.py:78 | live page: model answer rejected, rule answer shown; pytest
- "The rules read field names, not text." | src/gate/domain.py:45 | code read of truth
- "Five names count as personal data: ssn, dob, account_number, email and phone." | src/gate/domain.py:13 | code read
- "A name ending in `:masked` is not counted." | src/gate/domain.py:45 | live run: account_number:masked not flagged
- "The app does not inspect values, so a name outside that list passes." | src/gate/domain.py:45 | code read of the set test
- "Four destinations may hold no unmasked personal data." | src/gate/domain.py:14 | live runs flagged llm_vendor, app_log and ticket_comment
- "The five wrong proposals each fail a named check." | src/gate/domain.py:72 | live page: invented call rejected; evaluate 9/9
- "Four invented runs: dispute triage, identity documents, payroll sync and a clean run" | src/gate/domain.py:28 | live page
- "Five wrong answers written by hand" | src/gate/domain.py:95 | live page
- "nine rows: four cases and five wrong proposals." | src/gate/evaluate.py:12 | python -m gate.evaluate printed 9/9

- "Past 200 runs, new ones share an id and overwrite each other." | src/gate/api.py:60 | code read

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
