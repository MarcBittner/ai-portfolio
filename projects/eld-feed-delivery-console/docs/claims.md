# Claims

- "The payload is stored before it is converted." | src/eldhub/pipeline.py:41 | posted {"nonsense": true}: 202, stored, then held "missing hos"
- "The limit: some inputs break this." | src/eldhub/adapters.py:50 | posted a RoadLog ping with a 401 digit mph: worker logged OverflowError and a later good ping stayed queued
- "A RoadLog speed written as a whole number of about 400 digits stops the worker, and with it the deliveries." | src/eldhub/adapters.py:47 | posted a RoadLog ping with a 401 digit mph: worker logged OverflowError, later events stayed queued
- "The NorthAxle adapter publishes only after its four samples pass." | src/eldhub/api.py:117 | the draft spec gave 409 in the tests; the fixed spec published in the browser
- "The test compares speed and odometer with what the truck reported, within half a unit." | src/eldhub/pipeline.py:130 | read the comparison; wrong speed unit failed
- "The limit: it does not compare time, position or duty status, so a wrong time format can pass." | src/eldhub/sim.py:76 | tested a spec with epoch_ms and swapped duty codes: 4 of 4 passed
- "The database is the queue." | src/eldhub/pipeline.py:53 | ran the app on a local PostgreSQL
- "A worker claims queued events with FOR UPDATE SKIP LOCKED and finishes them in one transaction." | src/eldhub/pipeline.py:53 | pressed Crash a worker mid-batch: 200 queued before and after
- "The limit: the crash button raises an error in the same processing step, run from the web request." | src/eldhub/api.py:90 | read the handler
- "It does not kill a process." | src/eldhub/pipeline.py:75 | read the raise
- "Consent is applied when a delivery is created." | src/eldhub/pipeline.py:83 | tests: Quickpay received only Juniper Freight
- "A customer's queue gets readings only from carriers on its list." | src/eldhub/pipeline.py:84 | same test
- "The limit: the lists are fixed in code, with no way to withdraw consent in the app." | src/eldhub/db.py:11 | read the list and the API routes
- "About 600 new events are stored and repeats are ignored." | src/eldhub/sim.py:80 | browser: 600 new events, 30 redeliveries ignored
- "Press Test adapter: 0 of 4 sample payloads pass." | src/eldhub/sim.py:68 | browser: 0 of 4
- "An event id with an escaped NUL character gets a server error." | src/eldhub/pipeline.py:48 | posted an id with \u0000: HTTP 500

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local server with PostgreSQL 16.
- The Docker image was not built, so PostgreSQL 15 was not tried.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
