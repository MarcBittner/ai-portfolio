# What was run to check the README

Page built, app run locally with `python -m booking.prepare` and gunicorn, steps pressed in Chromium with a script. Tests: `pytest -q`, 9 passed; `npm test`, 2 passed.

The commands under Run it were run as printed in a fresh copy (Python 3.13 and Node 22): the tests passed and the page answered on port 8080.

- "Seats are counted, not bookings." | src/booking/services.py:50 | Party of three in Sunrise breathwork: 10 of 8 before, waitlisted after
- "Two people do not get the same last seat." | src/booking/settings.py:24 | 16 requests at once with curl for a class with 7 free seats: 7 booked, 9 waitlisted, 10 of 10 seats
- "A freed seat goes to the first party that fits." | src/booking/services.py:60 | pytest: party of two waits first, one person second, one seat freed: the single person moves up
- "Existing bookings survive the change." | src/booking/migrations/0002_waitlist_drop_promo.py:12 | pytest: a booking made on the old tables is kept with status booked
- "Tests: they cover both versions, the waitlist order, 16 bookings sent by eight workers in parallel, the migration and the API." | tests/test_booking.py:81 | Read: a pool of 8 workers takes 16 bookings, so at most 8 are under way together. pytest: 9 passed

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.
- The move to another database: only SQLite was used.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
