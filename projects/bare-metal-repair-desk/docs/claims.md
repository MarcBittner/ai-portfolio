# Claims behind the README

Numbers not found literally in the code, tests or data:

- 96 | fleet.go NewFleet: 4 sites x 3 racks x 8 servers; read from the running app

Counted in the code: 11 faults are the `add` calls in `NewFleet`; five repairs and one waiting are asserted in part by `TestSiteConcurrencyLimit` and read from the running app; four alert rules are in deploy/alerts.yml.

## Corrected sentences

- "the share of the downtime it is allowed in 30 days that is already gone" | fleet.go:301-324 | read in the code; on the live address Frankfurt shows 551 of 691.2 allowed minutes as 80%
- "one file for each of the five kinds of fault" | runbooks/, and fleet_test.go:96 | counted the files; the test looks for one for each kind

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with Go 1.22.12.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 2, after.webp after step 4.

## Unsure

Nothing.
