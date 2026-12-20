# move-in-service-resilience-lab

A resident moves into a rental. Behind one click, a backend has to set up power, internet, renters insurance, air filter delivery and pest control with five different partners, and it must not charge anyone twice or stall when one partner is down. This lab runs bursts of move-ins against simulated partners and checks four architecture decisions against the numbers that come out.

**Live demo:** https://move-in-service-resilience-lab.demo.tanglement.ai

## Try it (about 3 minutes)

1. Press **Normal day: 200 move-ins**. All five tasks finish for every move-in. The table lists four decisions, each with its requirement, target and measured value. All four are met.
2. Press **Insurance partner down**. The insurance partner hangs. After fifteen straight failures the circuit breaker skips it and queues those tasks for later. The other four tasks still finish for every move-in and p95 stays low.
3. Press **Same outage, circuit breaker off**. Every move-in now waits out three timeouts. p95 passes the target and decision 2 turns red.
4. Press **Lost replies, idempotency off**. The power partner commits a charge but its reply is lost, the retry charges again, and decision 1 reports duplicate charges. Tick **idempotency keys** and run again: zero duplicates.

The settings panel lets you change the burst size, pick any partner to take down, and toggle each protection yourself.

## What is real and what is simulated

- Real: the orchestration code (retries with backoff, per-partner circuit breaker and bulkhead, idempotency keys, timeouts), the percentile and histogram maths, and the checks that turn measurements into pass or fail.
- Simulated: the five partners. Their latency is fixed per partner plus seeded jitter; an outage is a call that hangs 400 ms and fails; a lost reply is a charge that commits and answers after the caller's 120 ms timeout, for every fourth move-in on the power partner. No money or real service is involved, and no model is called.

## Why it is built this way

- The domain logic does not know how a partner is reached. It talks to a `PartnerPort`, so the simulated partners can be replaced by HTTP clients without touching the orchestrator.
- Each of the five tasks runs on its own. One partner failing defers one task; it never fails the move-in.
- A decision is only worth recording if it can fail. Each decision here has a target, and the toggles show the configuration where the target is missed.

## Run locally

```bash
cd projects/move-in-service-resilience-lab
npm install
npm test
npm start    # http://localhost:8080
```

## Technical details

- TypeScript on Node 22 (native type stripping, no build step), no runtime dependencies. `node --test` for tests, `tsc --noEmit` for types.
- `src/orchestrator.ts`: `runTask` retries up to 3 times with 10 ms and 20 ms backoff, 120 ms call timeout. `src/resilience.ts`: `Breaker` (opens at 15 consecutive failures, half-open probe after 250 ms), `Bulkhead` (40 concurrent calls per partner), `withTimeout`, nearest-rank `percentile`.
- Idempotency: the key is `moveInId:task` and is reused on every retry; with the toggle off each attempt gets a fresh key. The partner simulation counts charges per `moveInId:task`; any count above one is a duplicate.
- `src/adr.ts` holds the four decisions and their targets: 0 duplicates, p95 at most 400 ms, at least 99% of healthy-partner tasks done, peak in flight at most 40.
- `POST /api/run` takes `{count (1-400), outage, breaker, idempotency, lostReply, seed}` and returns the report and the evaluated decisions. One run at a time per process. `GET /health` returns 200.
- Deploys as a 128 MB container, read-only filesystem, non-root.
