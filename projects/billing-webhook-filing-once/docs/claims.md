# Claims

- "The page opens on Replay the webhook: three deliveries, and the authority received 1 return." | public/index.html:72 | live page
- "Untick Protections on. The same deliveries now file 3 returns." | src/engine.ts:91 | live page and npm run eval
- "The retry gets the first receipt back instead of filing again." | src/engine.ts:136 | live page log: same key returned original receipt
- "Press Bad tax id, then Try a blind retry instead, which is blocked." | src/triage.ts:61 | live page: Blocked
- "The model picks from three actions." | src/triage.ts:3 | npm test
- "The model supplies no tax id or amount." | src/triage.ts:77 | read approve(); live approval sent the id on record
- "Retry is allowed when the error text says "timed out" or 503." | src/triage.ts:61 | live page and npm test
- "A repeated filing reuses the first receipt." | src/engine.ts:133 | live page
- "With protections on, a changed amount is flagged, not filed again." | src/engine.ts:107 | live page
- "Eight failures, each with a short story" | src/scenarios.ts:22 | npm run eval listed 8
- "All failures, protections on and off" | public/index.html:49 | live page table, 8 of 8 correct
- "Retries: waits grow with each attempt, in simulated time." | src/engine.ts:161 | read the code; live outage and lost reply runs showed 2 s
- "Limits: POST bodies over 16 KB are refused." | src/server.ts:36 | npm test sent 20,000 characters and got 413
- "Tests: 9 tests, plus an eval that runs all eight failures with protections on and off." | test/app.test.ts:25 | npm test, npm run eval

## Not run

- The five-attempt dead letter and the 90 second model timeout were not forced. No local run with a model.

## Pictures

pending

## Unsure

- none
