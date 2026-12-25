# Claims

- "**A suggested feature is taken only from six known names.**" | src/ivr_sim/extract.py:36 | read parse_model; FEATURES has six names
- "**A model note must cite an event number from the findings, written as #14.**" | src/ivr_sim/diagnose.py:118 | read narrate
- "**The call, the diagnosis and the verdict come from code.**" | src/ivr_sim/engine.py:135 | live demo: placed calls and diagnosed with the model box unticked
- "**The hardened client retries a timed-out payment only with an idempotency key**" | src/ivr_sim/engine.py:105 | live demo: hardened slow_payment 1 charge
- "The card is charged twice, 128.40 dollars each time." | src/ivr_sim/platform.py:40 | live demo: slow_payment naive gave ch_1 and ch_2 of 128.40
- "There is one charge." | src/ivr_sim/engine.py:100 | live demo matrix: hardened slow_payment correct, 1 charge
- "Payment calls time out after 4 seconds, and business hours run from 08:00 to 18:00." | src/ivr_sim/engine.py:19 | TIMEOUT_MS 4000; open_hours test
- "one SELECT statement, up to 600 characters, with at most 50 rows returned." | src/ivr_sim/api.py:52 | read QueryReq and query(); ran Charges per account
- "the last 60 of them." | src/ivr_sim/api.py:98 | read eviction

## Not run
- The pip line was checked in a separate virtual environment at the end of the batch.
- every Try it step was run on the live address

## Pictures
pending

## Unsure
none
