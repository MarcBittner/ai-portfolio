# Tour itinerary sync API

A small Python API for the data a touring crew depends on: the tour, its shows, who is on it and which flights each person is on. Phones, laptops and the web app all read the same record, so the API has to answer three questions well. Which version of this row is current? What changed since I last looked? Do our bookings still match what the airline says?

Open the live page and walk the five steps. Each one calls the real API.

1. **Data model.** Tour, shows, crew and flight legs, each row with a revision number.
2. **Two apps sync.** Each client app keeps a cursor into a change feed and pulls only what is new.
3. **Conflicting edits.** Two apps edit the same crew member from the same revision. The first write wins; the second gets a 409 with the current row, so the app can merge instead of overwriting.
4. **Reconcile.** Our bookings are compared with the provider manifest: wrong departure time, passenger count mismatch, a booking the provider does not know, a person with no live leg into a show city.
5. **Poll the flight feed.** Delay and cancel events change the legs and reach every client through the same change feed. Events are keyed by id, so a repeated poll changes nothing.

The flight feed here is a fixed stand-in with the shape of a booking provider's status events. There is no real airline or booking account behind it.

## Run

```
pip install -e '.[dev]'
pytest -q
uvicorn tour_sync.app:app --port 8080
```

## Technical details

- FastAPI, one process. State is an in-memory SQLite database with a relational schema (foreign keys, an index on person and departure, an append-only `changes` table); it resets on restart and is seeded with one tour. The SQL is plain enough to move to PostgreSQL unchanged apart from the key types.
- Optimistic concurrency: `PATCH /api/{person|leg|show}/{id}` carries `rev`; a mismatch returns 409 with the current row. Only whitelisted fields are editable.
- Sync: `GET /api/changes?since=<seq>` pages in `seq` order and returns the latest row state per change plus a cursor. `POST /api/clients/{name}/sync` runs a client replica against it; send `X-Full: 1` to rebuild from zero.
- Integration: `POST /api/integrations/flights/poll` applies each event once (`provider_events` primary key). Events for a flight nobody is booked on are recorded and reported, not dropped silently.
- Reconcile: `GET /api/tours/{id}/reconcile` returns findings with machine-readable issue names.
- Tests: `tests/test_sync.py` covers stale writes, cursor paging, event idempotency, reconciliation and field whitelisting.
