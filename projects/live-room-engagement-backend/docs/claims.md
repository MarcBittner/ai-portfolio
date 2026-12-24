# Claims

- "A retried tap is stored once." | src/lreb/store.py:103 | pressed the retry button: accepted, duplicate, duplicate; tests pass on memory and Postgres
- "Each user has a rate limit in each room." | src/lreb/api.py:89 | 12 taps: 10 accepted then 429; another user and another room accepted
- "A bucket holds 10 taps and refills at 5 a second." | src/lreb/api.py:39 | same run and burst button on local Postgres gave 11 accepted, 14 limited
- "Live listeners get grouped counts." | src/lreb/fanout.py:73 | ticker showed "clap x5" for a window
- "The experiment checks its split first." | src/lreb/experiment.py:48 | GET /api/experiment?scenario=srm: srm_ok false, verdict "do not read", metrics still returned
- "After about 25 days, a tap from the page no longer fits the time column and fails." | src/lreb/store.py:102 | moved live-now started_at back 2,600,000 s in local Postgres; POST reaction gave HTTP 500
- "One minute at 80 reactions a second is shown as billions of messages sent one by one, or 240,000,000 when grouped." | src/lreb/fanout.py:22 | GET /api/fanout?listeners=1000000&reactions_per_s=80

- "It passes with false positives at 10% or less, detection of a four point lift at 90% or more, the broken split caught and healthy splits flagged at 1% or less." | src/lreb/experiment.py:91 | pressed the tooling check on the live page: 3.0% false positives, 96.0% detected, caught

## Not run

- Try it steps 1, 2, 3 and 5 (all but the experiment check) were not completed on the live address: its database routes returned HTTP 500 on the day of writing. They were run on a local copy with Postgres. The fan-out step and the tooling check ran live.

## Pictures

- Pending, added later by script.

## Unsure

- None.
