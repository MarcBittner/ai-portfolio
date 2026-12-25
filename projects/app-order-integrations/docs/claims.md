# Claims

- "The order and its first step are saved together." | src/orders.ts:29 | tests with the email service down: checkout answers 201; live demo confirmed the buyer in 2 ms with email down
- "A retry from the queue carries the same key." | src/worker.ts:88 | tests and live demo with "reply gets lost": repeat calls ignored goes up, one charge
- "An outage slows the retries down." | src/worker.ts:97 | live demo with email down: card said it was paused after repeated failures, then recovered
- "A cancel during an unclear queued charge ends in a refund." | src/orders.ts:71 | test "cancel while the charge is in doubt still ends refunded" passed: one charge, one refund, no email

## Not run

- Docker image not built.
- `npm ci` and `npm test` (11 passed) were run in a copy against a local PostgreSQL 16; `node dist/src/main.js` answered /api/state.
- All Try it steps were run on the live address with Chromium.

## Pictures

pending

## Unsure

