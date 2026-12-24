# Claims behind the README

Numbers not found literally in the code, tests or data:

- 30 | src/fleet.rs tick evicts when `success_rate() < 0.7`
- 40 | src/fleet.rs tick evicts below `median * 0.4`

Counted in the code: seven machines are in `Fleet::sample`; three ticks is `PROBATION_TICKS`.

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with cargo 1.100.1 and cmake 4.5.1.

- 429, 503 and 404 answers: 503 and 404 are asserted in tests/gateway.rs. The 429 answer was read in src/gateway.rs `request_filter`; the test covers the full-memory rule behind it (src/fleet.rs).

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 4. after.webp is one **Stream reply** with attic-4090 unplugged and dorm-3080 on a power cut.

## Unsure

Nothing.
