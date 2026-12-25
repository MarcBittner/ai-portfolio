# Claims

Checked with Node 22: `npm test` (7 of 7 pass), the built server on a local port, and a Chromium walk of the live address.

- "In the outbox design the reply does not wait for a provider." | src/app/orchestrate.mts:144 | accepted time is set without waiting for a call; reply p95 12 ms at all six worker counts
- "The limit: the entries live in memory, and the 12 ms reply time is a fixed figure in the model, not a measurement." | src/app/orchestrate.mts:144 | `clock.now() + 12`
- "The outbox design retries with the same provider key." | src/app/orchestrate.mts:122 | internet outage run: 0 duplicate activations; sync chain 27
- "The simulated provider counts a repeated key once, so a lost reply does not activate the service again." | src/adapters/sim.mts:100 | same run
- "The outbox design pauses a failing provider." | src/app/orchestrate.mts:129 | outage run for each of the four services ended with all 1000 ready
- "A failed call is retried after a backoff that doubles, and five failures in a row for one service set a 15 second pause on it." | src/app/orchestrate.mts:129 | read the code (BREAKER_AFTER 5, BREAKER_OPEN_MS 15000, 1000 * 2^(attempt-1))
- "A sixth failed attempt marks the service for a person." | src/app/orchestrate.mts:133 | ran the built outbox design with a provider that always fails: 6 calls, state needs-person
- "The same settings give the same results." | src/adapters/sim.mts:96 | test "same scenario, same result"; local and live runs gave the same counts
- "Only the engine time on screen changes from run to run." | src/app/scenario.mts:128 | live showed 408 ms, local 38 ms, other totals equal
- "Six pass or fail checks on the run, with the observed value and a summary of counts and monthly billing" | src/app/scenario.mts:92 | live run showed six rows and the summary line

## Not run

- `docker build`: not run, images are not built here. The README prints npm commands only.

## Pictures

- pending

## Unsure

- none
