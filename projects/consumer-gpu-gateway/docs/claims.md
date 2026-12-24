# Claims behind the README

Numbers not found literally in the code, tests or data:

- 30 | src/fleet.rs tick evicts when `success_rate() < 0.7`
- 40 | src/fleet.rs tick evicts below `median * 0.4`

Counted in the code: seven machines are in `Fleet::sample`; three ticks is `PROBATION_TICKS`.

## Corrected sentences

- "a request that gets no answer moves to another machine" | src/gateway.rs, `fail_attempt` | on the live address, with attic-4090 unplugged, the event list says it did not answer and the request was retried elsewhere
- "A reply can still break off, and is then billed up to the last word that arrived." | src/gateway.rs:254-260 | seen on the live address in Try it step 3, and asserted in tests/gateway.rs
- "Speed is the card's rated speed until the measured speed drops below 60% of it." | src/fleet.rs:94-101 | read in the code
- "The setting you use to break a machine is not part of the score." | src/fleet.rs:103-107 | read in the code; on the live address the first request still went to the unplugged machine
- "A body that is not JSON is refused and leaves no span." | src/gateway.rs:138-146, 243 | on the live address a broken body got a 400 and the ledger stayed empty; an unknown model got a 404 and one row
- "There is no timer, so nothing is evicted until someone presses it." | src/api.rs:141 | the only call to `tick` outside the tests; after failed requests on the live address all five machines were still serving

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with cargo 1.100.1 and cmake 4.5.1.

- 429, 503 and 404 answers: 503 and 404 are asserted in tests/gateway.rs. The 429 answer was read in src/gateway.rs `request_filter`; the test covers the full-memory rule behind it (src/fleet.rs).

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 4. after.webp is one **Stream reply** with attic-4090 unplugged and dorm-3080 on a power cut.

## Unsure

Nothing.
