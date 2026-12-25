# Claims

- "A model answer is checked before use." | src/ask.ts:52 | npm test 8/8; live demo showed "model filter matched no contacts; rules used"
- "A model filter that matches no contact is set aside, the rules take over and the page says so." | src/ask.ts:54 | read
- "You can see the filter." | web/main.tsx:63 | live demo
- "One query is checked against a plain scan." | tests/core.test.ts:16 | npm test "search agrees with a brute-force scan"
- "The match score is a fixed formula." | src/match.ts:22 | live demo showed 1 and 0.9
- "Queues up to 100 simulated searchers on the server and reports search latency" | src/app.ts:38 | live demo: 300 requests
- "a question is cut to 200 characters and a JSON request body is limited to 8kb" | src/app.ts:19 | read
- "The 150,000 contacts and their companies are invented." | src/data.ts:22 | read generator

## Not run
- `npm start`: not started locally; Try it was done on the live demo. `npm ci`, `npm test`, `npm run build` were run.
- The browser extension: not loaded in a browser.

## Pictures
pending

## Unsure
- none
