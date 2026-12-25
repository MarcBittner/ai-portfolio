# Claims

- "Fixed rules decide the risk, not a model." | src/rxdesk/rules.py:17 | live page: five findings for the first patient, pytest rules tests
- "A sentence is checked against the records it cites." | src/rxdesk/note.py:74 | live page: fentanyl sentence refused; local: a claim with a spelled-out number and an unlisted drug passed, as the limit says
- "The drafter is not given the patient's name or birth date." | src/rxdesk/note.py:16 | read facts(); pytest
- "The database refuses to edit or delete audit rows." | src/rxdesk/schema.sql:19 | pytest test_audit_log_cannot_be_changed; truncate tried locally and it succeeded, as the limit says
- "Waiting prescriptions first, ordered high risk, needs review, then no findings" | src/rxdesk/api.py:68 | live page queue
- "The app drops and rebuilds its tables each time it starts" | src/rxdesk/__main__.py:7 | read; schema.sql starts with DROP TABLE

## Not run

- `export DATABASE_URL` was run with a throwaway PostgreSQL: npm ci, build, test, pytest (17 passed) and the server with /health. A model key was not set. All five Try it steps were run on the live address.

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
