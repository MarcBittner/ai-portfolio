# Claims behind the README

Numbers not found literally in the code, tests or data:

- 96 | fleet.go NewFleet: 4 sites x 3 racks x 8 servers; read from the running app

Counted in the code: 11 faults are the `add` calls in `NewFleet`; five repairs and one waiting are asserted in part by `TestSiteConcurrencyLimit` and read from the running app; four alert rules are in deploy/alerts.yml.

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with Go 1.22.12.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 2, after.webp after step 4.

## Unsure

Nothing.
