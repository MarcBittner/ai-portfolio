# Claims checked for the README

- "The model only proposes." | src/roidesk/api.py:135 | pressed Read the letter with AI: the scope on file line was unchanged and the audit says scope not changed
- "The limit: the page compares record types, not dates." | src/roidesk/api.py:143 | read the read route: differs is built from record types
- "Code checks the model against the letter." | src/roidesk/ai.py:32 | pytest test_model_cannot_widen_the_request dropped a billing record, HIV and a later end date
- "The limit: it does not check meaning, so a birth date returned as a start date passes." | src/roidesk/ai.py:44 | read_letter with a fake model returning from 1984-03-12: kept, nothing dropped
- "The server decides release." | src/roidesk/api.py:198 | POST release on an unconfirmed request answered 409 "Patient chart not confirmed"
- "A second release returns the request with the same stored package." | src/roidesk/api.py:195 | pytest: the second release gave the same package and audit length
- "Sensitive records need permission by name." | src/roidesk/rules.py:30 | released Maria with no box ticked: psychotherapy and addiction notes withheld
- "A patient can have the last two unnamed, and not psychotherapy notes." | src/roidesk/rules.py:42 | ticked psychotherapy for Theo through the API: still withheld, HIV included
- "A chart with another birth date is refused." | src/roidesk/api.py:183 | pressed Confirm this chart on NH-33902: "Date of birth differs: this chart cannot be used"
- "The tests and python -m roidesk drop and rebuild its tables there." | src/roidesk/__main__.py:7 | read __main__ and db.reset()

## Not run

- The Try it steps were run with a headless browser on the live address.
- Run it was run on a copy of the folder with Python 3.13, PostgreSQL 16 and port 8084, not 3.11, 15 and 8080.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
