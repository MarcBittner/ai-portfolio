# Claims

- "The new layout is translated into one internal shape." | src/authdesk/feed.py:65 | live: new adapter gave 1 added, 3 updated, 2 held back
- "Doubtful rows are held with a reason." | src/authdesk/feed.py:126 | live: AUTH-5008 and AUTH-5041 held with reasons
- "Schema changes run in three steps." | src/authdesk/api.py:171 | live: expand, three backfills, drop, each reporting the old response unchanged
- "Payer file writes go to both column sets while both exist." | src/authdesk/feed.py:84 | pytest 7 passed, including a payer file at each step
- "Add columns, copy rows in batches of 15, drop the old column." | src/authdesk/db.py:9 | live: 15, 15, 6 rows backfilled
- "Each step compares the old response before and after, and rolls back if it differs." | src/authdesk/api.py:190 | read api.py and run()
- "Visits at risk | By default, upcoming visits that are denied, pending, expiring first, out of units or without an authorization." | src/authdesk/api.py:87 | read the CASE; tests ran
- "Data: forty invented members with dates set around 1 March 2027. It resets when the app starts." | src/authdesk/db.py:9 | read seed and lifespan
- "**Visits at risk** reads 25 of 40, each with a reason under **State**." | src/authdesk/db.py:74 | live: Visits at risk 25 of 40
- "1 authorization is added, 3 are updated and the count drops to 21." | src/authdesk/feed.py:52 | live: 1 added, 3 updated, 21 of 40

## Not run

- `pip install -e ".[dev]"` as printed: dependencies installed with uv; tests run with PYTHONPATH=src against PostgreSQL 16, not 15.

## Pictures

pending

## Unsure

none
