# Claims

- "The marketplace rules decide." | src/channelhub/fixes.py:120 | local: bad fix on Meridian Market refused; Suggest fix passed on Tallowpost
- "A model is opt-in." | src/channelhub/fixes.py:130 | read suggest; no model server set up here
- "Stock is guarded in the database." | src/channelhub/orders.py:48 | local: burst accepted 10 of 21 units, stock left 0; pytest 46 passed
- "Orders for 21 units meet 10 in stock, and stock stops at 0." | src/channelhub/orders.py:12 | local: burst output
- "**Error budget:** the target is 99 percent of publishes within 15 seconds. The first 150 events are seeded history." | src/channelhub/config.py:30 | local: Platform screen showed 99% within 15.0 s
- "**Visitors:** data is seeded per session, with 20 products. Old sessions are removed, and **Reset demo** makes a new one." | src/channelhub/config.py:32 | read api.py session

## Not run

- `go run ./cmd/adapterd` was run as a built binary; `uvicorn` was run with `PYTHONPATH=src` on another port.
- There is no live address; the steps were run on a local server.

## Pictures

pending

## Unsure

none
