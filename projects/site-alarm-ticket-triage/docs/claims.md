# Claims

- "The cause comes from the site's equipment tree." | src/alarmdesk/correlate.py:55 | live app, Ashburn ticket: root ups-a with pdu and rack alarms under it
- "Within one replay, an alarm can join one higher up the tree that fired up to 10 minutes before it." | src/alarmdesk/correlate.py:13 | python -m alarmdesk.evaluate: 4 misses, sea1-026
- "It is dropped if it is longer than 300 characters or has a run of digits whose value is not in the ticket's facts." | src/alarmdesk/draft.py:52 | pytest -q, 17 passed
- "A forced door gets past planned work." | src/alarmdesk/data.py:22 | live app, Dallas: three alarms suppressed, door ticket P1
- "In the variant with a late alarm, that alarm opens its own ticket in all four runs, and the page lists this as a miss." | src/alarmdesk/evaluate.py:64 | live app, Show the eval
- "Four tickets that nobody acknowledged page their on-call lead." | src/alarmdesk/tickets.py:73 | live app, Let 30 minutes pass
- "Up to 500 lines are accepted per replay." | src/alarmdesk/ingest.py:10 | read only
- "sending the same storm again in one session opens no new ticket." | src/alarmdesk/tickets.py:30 | pytest -q

## Not run

The Try it steps ran on the live address. run.sh was not used; the tests and evaluation ran with a local virtual environment.

## Pictures

Pending.

## Unsure

None.
