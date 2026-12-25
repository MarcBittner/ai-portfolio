# Claims

- "A payout and its event are written together." | src/service.ts:105 | read post(): one transaction holds the payout, both entries and the outbox row; npm test
- "One key per account pays once." | src/db.ts:23 | npm test: same key returns the same payout; local run showed idempotent-replay true
- "The safe path checks and writes in one step." | src/service.ts:112 | npm test: concurrent requests, safe path never overdraws
- "Failed delivery is retried, then set aside." | src/service.ts:170 | npm test: outage backs off then dead-letters
- "The waits are 10 and 20 seconds on a simulated clock" | src/service.ts:170 | computed from 2 ** attempts * 5
- "Ten $20 payouts hit a balance of $50 and two are accepted." | src/service.ts:130 | npm test race test
- "one payout above $5,000 is refused" | src/service.ts:14 | read DAILY_LIMIT_CENTS (500000 cents)
- "three accounts" | src/service.ts:38 | read the seed

## Not run

- The container image was not built. There is no live demo to walk. Race, naive path on a fresh start was checked through npm test, not by clicking.

## Pictures

pending; there is no live address, so they need a local run

## Unsure

none
