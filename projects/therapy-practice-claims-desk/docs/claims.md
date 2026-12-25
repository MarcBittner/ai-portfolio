# Claims

- "Names and numbers are masked first." | src/practice_desk/phi.py:56 | redact(): "Priscilla", "March 3", "5105550194" got through
- "Some bad drafts are thrown out." | src/practice_desk/draft.py:40 | validate(): token, name, code, digit rejected; "four hours" and "schizophrenia" accepted
- "The billing code comes from the clock." | src/practice_desk/cpt.py:35 | read decide; pytest
- "Signed notes are locked by the database." | src/practice_desk/schema.sql:1 | live edit refused by trigger notes_lock
- "A retried claim is not billed twice." | src/practice_desk/api.py:300 | TestClient flaky submit gave 504 then the same claim; second key 409
- "Signing asks for an acknowledgement when the masked transcript matches a short list of risk words." | src/practice_desk/draft.py:16 | sign without ack gave 422
- "The table holds about 400,000 rows." | src/practice_desk/api.py:424 | live plan showed 400,014 rows
- "A plain function picks it from minutes and two clinician flags." | src/practice_desk/cpt.py:35 | read
- "Ingest is keyed on file and line, so loading a file twice adds nothing." | src/practice_desk/api.py:373 | second ERA-1216 ingest: 0 new lines

## Not run

- none
- The five Try it steps were not all clicked in one pass; step 4's lost reply was run through the test client.

## Pictures

- pending

## Unsure

- none
