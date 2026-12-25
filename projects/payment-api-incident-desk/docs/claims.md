# Claims

- "The replay uses the API's request handler." | src/replay.ts:35 | read: replay builds a LiabilityApi and calls handle; src/app.ts builds another
- "Both replays get the same list of requests." | src/replay.ts:19 | npm test; live demo replay with and without fixes showed the same per bank request counts
- "One slow bank can use up the shared connections." | src/pool.ts:1 | npm test: one slow bank slows the healthy ones until the breaker is on; live demo Bluefin showed no_free_connection
- "A breaker holds payments to a failing bank." | src/api.ts:104 | read handle and breaker.ts
- "Read **Payments debited twice** (197) and **Failed requests (5xx)**." | src/replay.ts:5 | live demo, no fixes: 197; with fixes: 0
- "up to seven of the most frequent problems" | web/app.tsx:122 | read the slice

## Not run

- The container image was not built. The curl line was not run.

## Pictures

pending

## Unsure

none
