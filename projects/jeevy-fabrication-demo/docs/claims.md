# Claims behind the README

Behaviour was checked on the live demo (Chromium for the Try it steps, plain HTTP requests for the break attempts). See "Not run".

- "Promotion needs a passed gate." | src/shopline/registry.py:152 | Live: default model passed and was promoted; with Shielding gas unticked the gate blocked and the button was disabled
- "Without gas readings, AUC fell from 0.796 to 0.649 and the model was blocked." | src/shopline/registry.py:112 | Live: unticked Shielding gas after promoting, trained: 0.649 against 0.796
- "A model that passed earlier can still be promoted later and replace a better champion." | src/shopline/registry.py:152 | Live: trained L2 1 and L2 5, promoted the first (AUC 0.796), then the second (0.789) was accepted
- "The default split is by job." | src/shopline/features.py:84 | Live: "no job appears on both sides"; random split: "100 jobs appear on both sides", blocked
- "A resent sample is stored once." | src/shopline/ingest.py:23 | Live: same sample sent again with another current: accepted 0, duplicates 1
- "A 9999 A reading is kept out of the samples table." | src/shopline/contract.py:58 | Live: quarantined 1, accepted 0. An unknown device with a 1900 date was accepted
- "A second bad sample with the same device, number and error type is not saved while the first is open." | src/shopline/ingest.py:70 | Live: 8888 A after 9999 A under one number: new_dead_letters 0
- "A large gas-flow drift can be flagged." | src/shopline/line.py:72 | Live: W-07 "Sensor drift"; live scores 50% of 2 welds flagged against 18% in history
- "The weld history and the two practice indexes on the data tab are the same for all visitors." | src/shopline/perf.py:66 | Read the code: the index is made on one shared table with no visit column
- "100 jobs and 1,506 welds." | src/shopline/seed.py:63 | Seed script on the generator: 1,506 joints, 1,499 inspections
- "First model: on 374 held-out welds, flagging the riskiest 20% found 62% of the defects, against 50% for the simple rules it replaced." | src/shopline/registry.py:67 | Live: first training run, "62% against 50%" on 374 joints
- "some malformed values, such as a number too large to be finite, make the whole batch fail with a server error." | src/shopline/ingest.py:70 | Live: amps 1e400 returned 500

## Not run

- The "Run it" test and server commands against a real PostgreSQL: the session runs as root, which the installed server refuses to start under, and an in-process substitute could not handle concurrent connections. The virtual environment and install commands ran.
- The container image: not built.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
