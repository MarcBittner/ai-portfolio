# What was run to check the README

App run locally with `python -m campusdesk` against PostgreSQL 16, steps pressed in Chromium with a script. Tests: `pytest -q` with `DATABASE_URL` set, 7 passed.

The commands under Run it were run as printed in a fresh copy (Python 3.13), with the database address changed to a local PostgreSQL 16: the tests passed and the page answered on port 8080.

- "Harbor Community College is "Blocked", and its engineer has 66 hours due with 60 available." | src/campusdesk/db.py:13 | Read from the page after Reset sample data: 66 (over), 60
- "Under Engineer, choose the person with 72 hours available." | src/campusdesk/db.py:12 | 36 hours a week times 2. Chose that person: 66 of 72, no overload left
- "The checks pass, and 33 rows stay rejected." | src/campusdesk/api.py:71 | Done in the browser: the link reads Download rejected rows (33), 7 students and 26 enrollments
- "Six checks on the last load: five show their numbers, one lists the fields that are not mapped" | src/campusdesk/rules.py:51 | Called `gate` with a full mapping and with two fields missing: the first check reads "All mapped" and "Not mapped: email, gpa", the other five show counts or hours
- "Rows are accounted for." | src/campusdesk/rules.py:57 | First load: 1686 = 830 + 856 and 2740 + 2839 = 5579 hours. After the fixes: 1686 = 1660 + 26 and 5492 + 87 = 5579
- "In the sample, that total is worked out from the same file." | src/campusdesk/extracts.py:87 | Read
- "A second load does not double the data." | src/campusdesk/schema.sql:25 | Loaded twice and counted desk.enrollment for the campus: 1660 both times
- "Go-live needs a passing load." | src/campusdesk/api.py:161 | Posted go-live without a load: 409. Changed a mapping on a live campus: Not loaded
- "A wrong mapping can still pass: with the first name taken from the last name column, the checks stayed green." | src/campusdesk/rules.py:23 | Set first_name to LAST_NAME and loaded: Ready for go-live
- "A few bad rows do not stop a campus." | src/campusdesk/rules.py:7 | 1.7% and 1.5% rejects pass; 10.9%, 10.7% and 50.8% fail
- "if two term codes are set to the same platform term, a load can stop with a server error instead of a reason." | src/campusdesk/rules.py:43 | Set 202680 to 2026SP and loaded: HTTP 500, unique key violation in desk.publish; status stays Not loaded, go-live 409

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.
- The Docker image: the build stopped because this network refuses the Debian package server.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
