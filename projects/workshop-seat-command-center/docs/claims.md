# Claims

- "A new workshop code gets no script until all five checks pass." | src/workshopcc/app.py:61 | live demo: Check and build scripts before the fix showed two failures and "Blocked"; AppTest: after booking, 500 more seats under the same code still built scripts, which is the stated limit
- "The limit: once a code is booked it is not checked again, so a changed plan under that code gets scripts unchecked." | src/workshopcc/app.py:58 | AppTest: booked, set Data engineer seats to 500, pressed check: "Setup script for 552 seats"
- "The teardown drops what the setup creates." | tests/test_rules.py:46 | pytest, 11 passed
- "New seats carry their own expiry." | src/workshopcc/provision.py:45 | read expires_in and the DAYS_TO_EXPIRY line; script text seen in the live demo
- "The app writes commands and a person runs them." | src/workshopcc/access.py:65 | read the sources: no platform client; live demo: Mark these fixed took gaps from 8 to 6
- "All five checks pass, and a setup script for 112 seats appears with its teardown script." | src/workshopcc/provision.py:56 | live demo, EU region after the fix
- "One rehearsal warehouse went from about $35 to $610 a day." | src/workshopcc/store.py:34 | live demo write-up
- "The month-end forecast rises by the cost of the workshop, $321." | src/workshopcc/provision.py:52 | live demo: $21,989 before booking, $22,310 after
- "The two rows of a person who left drop off the list, and open access gaps fall from 8 to 6." | src/workshopcc/access.py:65 | live demo
- "The access review applies five rules: a leaver still active, an admin without MFA, a workshop seat past its end date, an access key older than 90 days, and an active admin idle for more than 90 days." | src/workshopcc/access.py:8 | read the RULES list; pytest
- "A code is 3 to 21 capitals, digits or underscores and starts with a letter." | src/workshopcc/provision.py:52 | read the pattern; pytest refused codes "X", "LAB-1" and "lab; DROP"

## Not run

- `docker build`: not printed. The pytest run used a local environment; no Docker image was built.

## Pictures

pending

## Unsure

none
