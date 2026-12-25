# Claims checked

- "A model reply is checked before it is shown as the answer." | src/fleetops/engine.py:101 | verify.check run on sample texts; stub reply tagged offline was not used
- "Code finds the problems; the model only writes explanation text." | src/fleetops/engine.py:78 | evaluate run with no gateway, 20 of 20 found in each split
- "A failed check shows the built-in text." | src/fleetops/model.py:52 | stub replies: {} and empty content gave the built-in text; empty choices, null content and a list gave status 500
- "Applying needs an approval first." | src/fleetops/store.py:44 | apply before approve gave 409; approving the 24-server change gave 409; its canary approved and applied
- "It needs at least three failed servers and at least 75% of the servers with that value that reached the stage." | src/fleetops/analyse.py:10 | read in code; tests and evaluate run
- "The evaluation needs recall, precision and right-fix rate of at least 0.95." | src/fleetops/evaluate.py:11 | python -m fleetops.evaluate, gate passed

## Not run

- Docker build and run.

## Pictures

- docs/main.webp and docs/after.webp: pending.

## Unsure

- None.
