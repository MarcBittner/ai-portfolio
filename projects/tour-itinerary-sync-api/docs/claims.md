# Claims

Local runs: `pip install -e '.[dev]'`, `pytest`. Live: headless Chromium, 2026-12-24.

- "A stale edit is refused." | src/tour_sync/service.py:48 | live Edit from iOS, then web: 200 then 409
- "An edit carries the revision it was made from." | src/tour_sync/app.py:24 | read the Patch body
- "If the row has moved on, an edit of listed fields with text values gets a 409 with the current row." | src/tour_sync/service.py:48 | live step 3
- "It checks the revision, not whether the two edits touch the same field." | src/tour_sync/service.py:48 | read update()
- "Apps pull from a cursor." | src/tour_sync/app.py:72 | live: second iOS sync pulled 0
- "Changes go into a numbered feed." | src/tour_sync/db.py:20 | read the changes table
- "A sync reads the entries after the app's number into a copy the server keeps for that app." | src/tour_sync/app.py:72 | read client_sync; live pulled 5 after the poll
- "Each entry carries the row as it is now, not as it was then." | src/tour_sync/service.py:72 | read changes_since
- "A repeated feed event is skipped." | src/tour_sync/service.py:97 | live Poll again: four duplicate-ignored
- "Events are stored by id." | src/tour_sync/service.py:97 | read poll_provider
- "The check is by id alone, so a corrected event with a used id is skipped too." | src/tour_sync/service.py:97 | read poll_provider
- "Reconciling reports and does not fix." | src/tour_sync/service.py:122 | read reconcile(): no writes
- "It flags legs whose status is `cancelled`, passenger counts and departure times that differ from the provider's list, flights only one side has, and people with no live flight into a show's airport." | src/tour_sync/service.py:122 | live Reconcile before and after the poll
- "A departure time passes if any traveller's matches, and a flight the provider does not know gets no other check." | src/tour_sync/service.py:140 | read reconcile()
- "Airport ORD is skipped in the last check." | src/tour_sync/service.py:153 | read reconcile()

## Not run

- Run with `--port 8080`: run on port 8128 instead.

## Pictures

Pending.

## Unsure

None.
