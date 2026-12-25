# Claims

Checked with `npm test` (7 of 7 pass), `npm run eval` (each image as expected) and a Chromium walk of the live address.

- "Time is simulated." | src/fleet.ts:181 | live: +1 min and +10 min moved the clock
- "Idle stops and memory failures happen when you move the clock, so they can be tried in seconds and tested." | src/fleet.ts:181 | live walk and tests
- "An image is checked before the canary starts." | src/rollout.ts:26 | live: open-net was blocked
- "Five checks cover boot time, two addresses that must be denied, one that must be reachable, and a snapshot round trip." | src/evals.ts:9 | live rollout table showed five rows
- "The limit: they read the image's settings, so a memory leak passes them." | src/evals.ts:9 | live: leaky image passed all five
- "A leaking canary is rolled back." | src/rollout.ts:57 | live: leaky showed rolled back
- "Each stage runs a calculation of memory growth from the image's settings." | src/rollout.ts:44 | read the code
- "A leak stops the rollout, and running sandboxes on that image are stopped and moved to the stable one." | src/rollout.ts:57 | test for rollback; live walk
- "The metadata address is denied for an image with open traffic too." | src/images.ts:28 | read the code; the metadata check passed for open-net
- "The limit: the rule compares the exact text 169.254.169.254, so another spelling of that address is not caught." | src/images.ts:28 | read the code
- "Page buttons, JSON API and agent tools share one action table." | src/session.ts:24 | read the code; API and MCP test
- "Up to 60 recent log entries" | src/fleet.ts:50 | read the code

## Not run

- `docker build`: not run, images are not built here.
- `npm` commands were run with Node 18 and 20.

## Pictures

- pending

## Unsure

- none
