# Claims

Runs were made on a local copy with the commands under Run it. A Chromium browser did the page steps, `curl` the rest.

- "**A license is a condition, not a bonus point.**" | server/matching.js:18, server/app.js:90 | The page offered two therapists for New York and hid three. Attempt to break it: a booking sent straight to the server for a therapist licensed only in California was refused with 422.
- "**An insurer outage does not stop a booking.**" | server/eligibility.js:1, server/eligibility.js:21, server/app.js:107 | With the outage ticked: three calls answered 503, coverage pending, session booked, and **Re-check coverage** gave "Harbor Health PPO, $25 copay".
- "**The same request twice makes one booking.**" | server/app.js:82, server/app.js:84, server/app.js:27 | Same key, same time: 200 with the same number. Same key, other time: 422. New key, same time: 409. No key: 400. The limit of 500 was read in the code, not run.
- "**The insurer's format stays in one file.**" | server/eligibility.js:25, server/insurer.js:5 | Searched the code for `elig_cd`: apart from the tests, only the adapter and the stand-in insurer use it.
- "**Tests:** ten tests cover licensing, ranking, the insurer's format, retries, timeouts, repeated requests, taken times and input errors." | tests/api.test.js:38 | `node --test tests/*`: 10 tests, 10 pass, on Node 22.24 and Node 20.20.
- "That works on Node 20, but current Node 22 refuses it." | package.json:11 | The same folder argument gave 10 passes on Node 20.20 and "Cannot find module" on Node 22.24.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.

## Pictures

Pending: `main.webp` and `after.webp`. The old `docs/screenshot.png` is no longer linked.

## Unsure

None.
