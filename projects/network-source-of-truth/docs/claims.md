# Claims checked for the README

- "Device and address writes share one set of rules." | src/dcim/services.py:36 | Read the write routes in src/dcim/views.py. Saved a device straight through the model on an occupied unit: accepted, so the README says so
- "Two callers do not get the same space." | src/dcim/services.py:39 | Sent eight requests for one rack unit at once: one 201 and seven 409. tests/test_rules.py does the same for addresses
- "Eight requests for one rack space at once gave one success and seven refusals." | src/dcim/services.py:39 | Same run
- "Messages are queued after the change is saved." | src/dcim/services.py:18 | A refused placement added no change record. With Redis stopped, an allocation answered 500, the address was saved, and its delivery stayed at queued with 0 attempts
- "Speed is measured on the spot." | src/dcim/performance.py:26 | Pressed both compare buttons. The plan under "With GiST index" used dcim_ipaddress_address_key
- "The same 50 devices take 201 database queries in a simple loop and 1 in the tuned version." | src/dcim/performance.py:34 | Read in the local app
- "The delivery table shows the second message arriving after two attempts." | src/dcim/jobs.py:36 | Read in the local app: delivered, 2 attempts, HTTP 200
- "4 sites, 40 racks, 280 devices and over 60,000 addresses." | src/dcim/management/commands/seed.py:14 | 4 sites with 10 racks each, 7 devices per rack; the page counted about 63,408 addresses
- "A failed delivery gets up to three more tries." | src/dcim/jobs.py:25 | Read the code: Retry(max=3)
- "It misses other risks, such as adding a required column." | src/dcim/migration_check.py:5 | Typed ADD COLUMN x int NOT NULL into the box: No blocking statements found

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally with PostgreSQL 16 and Redis. The ports differed from the printed ones, set through the same two variables.
- The Docker image: there is no Docker service here.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
