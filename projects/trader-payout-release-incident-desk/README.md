# trader-payout-release-incident-desk

The operating side of a payments back end for funded traders: how a new build reaches payouts without hurting them, what pages someone, and how the incident is closed. The service underneath is TypeScript on Node with PostgreSQL and a React front end: an onboarding gate, one ledger pair per payout, and delivery to a payment gateway through an outbox.

**Live:** https://trader-payout-release-incident-desk-demo.tanglement.ai (made-up data, no sign-in; everything runs in memory).

## Try it in three minutes

1. **Ship a bad build, safely.** Build v2 has a defect: the gateway rejects its payloads. Press *Start canary v2 (defective)*, then *Send 10 payouts*. Three of the ten ride on v2 and fail; seven on v1 are paid. The live state panel shows the delivery success rate under its 99% objective, and a page.
2. **Run the release gate.** It sees the canary failing and rolls v2 back on its own. Unpaid payouts move back to v1. The runbook in step 2 fills in as the incident is confirmed and mitigated.
3. **Recover and close.** *Wait 60 seconds, dispatch* delivers the three moved payouts. *Resolve* refuses while anything is queued, then closes the incident and prints the postmortem: time to detect, mitigate and resolve, payouts lost (0), duplicate payments (0).
4. **Ship a good build.** Start the healthy canary, send ten payouts, run the gate: it promotes v2 to all payouts.
5. **Payout correctness.** Casey is still onboarding and is refused. Avery sends $200 twice with one Idempotency-Key and gets one payout. The invariants panel checks that ledger lines sum to zero, no balance is negative and no payout reached the gateway twice.

## Why it is built this way

- A release is judged by the same measure users feel: delivery success against an objective. The gate needs a minimum number of canary deliveries before it decides, so a quiet canary waits and a failing one cannot be promoted by hand.
- Rollback is a data move as well as a route change: unpaid payouts assigned to the bad build are reassigned, so nothing is lost and nothing is paid twice.
- The page fires on burn rate (14.4x, the fast-burn threshold for a 99% objective), not on a single error. One open incident at a time, with a timeline that records detection, mitigation and resolution.
- Every request has an id (taken from `x-request-id` if it is well formed, else generated), echoed in the response and written as one JSON log line. `/metrics` serves Prometheus text.
- The ledger is double entry and append only. A payout row, its two ledger lines and its outbox row are written in one transaction, so money never moves without an event to deliver.

## Run it

```bash
cd projects/trader-payout-release-incident-desk
npm install
npm run build   # bundles the React front end
npm test
npm start       # http://127.0.0.1:8080
```

## Technical details

- **Runtime.** Node 22 running TypeScript directly, no framework; `GET /health`. PostgreSQL is PGlite (in-process). The front end is React 19 + TypeScript in `web/`, bundled by esbuild into `public/app.js`.
- **Routes.** Payout core: `/api/accounts`, `/api/payouts`, `/api/race`, `/api/gateway`, `/api/dispatch`, `/api/tick`, `/api/replay-dead`, `/api/outbox`, `/api/checks`. Operations: `/api/traffic`, `/api/release` (+ `/canary`, `/evaluate`, `/promote`, `/rollback`), `/api/incidents` (+ `/resolve`), `/api/metrics`, `/api/logs`, `/metrics`.
- **Release.** `src/service.ts`: `payouts.build` records which build handled a payout; 3 of every 10 payouts go to the canary at 30%; the gate returns wait, promote or rollback.
- **Time.** A logical clock drives retry backoff (`2^attempt * 5` s) and incident timestamps, so a 60-second wait is a button press. A production system would use SQS or `FOR UPDATE SKIP LOCKED` for the outbox and a real alert manager.
- **Tests.** `test/ops.test.ts` (rollback, promotion, wait, paging, resolve, outage, HTTP request ids and metrics) and `test/app.test.ts` (onboarding gate, idempotency, race, outage replay, lost acknowledgement).
- **Not covered.** Authentication, real KYC, a real gateway, multi-instance deploys, per-account daily limits.
