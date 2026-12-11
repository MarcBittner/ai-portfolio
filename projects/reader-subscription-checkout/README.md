# Subscribe once, charge once

A reader subscribes to a writer's publication for $8 a month. This demo follows that Subscribe button from the click to the first card charge, shows what goes wrong when the network misbehaves, measures how fast three designs stay under load, and includes the written proposal for moving from one design to the next.

**Live:** https://reader-subscription-checkout.demo.tanglement.ai

![The demo after a payment timeout with protections off: two charges](docs/screenshot.png)

## Try it (three minutes)

1. The page opens on **Payment times out**. With protections on: one subscriber, one charge.
2. Untick **Protections on**. The same failure now charges the reader's card twice.
3. Under **Latency under load**, compare the three designs on a normal day, in a launch-day spike and with a slow payment processor.
4. Read **The proposal**: problem, targets, options with tradeoffs, a recommendation, a rollout behind a flag where every step can be undone, and what to watch.
5. Under **The short version for Product**, ask a model to write three sentences, then press the button that shows a bad draft being rejected.

All data is made up. The payment processor is simulated; no money moves.

## Why this fits a full-stack payments role

Payments work on a subscription product is two jobs at once: keep the money correct when calls fail and repeat, and keep shipping the subscribe-flow features that drive revenue. This demo does both in one place:

- **Correct money.** Idempotency keys from the browser through to the processor charge, and an outbox written in the same Postgres transaction as the subscriber, so a retry, a double click or a crash never charges twice or loses a charge.
- **Proposal to measurement.** The page carries the written proposal, the targets, a flagged rollout (1%, 10%, 50%, 100%) and the numbers to watch, the same loop as running an experiment on the subscribe flow.
- **The stack.** TypeScript on Node with a Postgres schema (PGlite), a plain HTML front end and a model call that is checked by code before anyone sees it.

## Why it is built this way

- **The same key all the way down.** The browser sends an idempotency key with Subscribe, and billing reuses one key per first charge, so a retry anywhere returns the earlier result.
- **The event is saved with the subscriber.** Writing both in one transaction (an outbox) means a crash cannot leave a subscriber who is never billed.
- **The simplest design that meets the targets wins.** A workflow engine also passes; the queue passes with fewer things to run.
- **Code decides, the model writes.** The recommendation and every number come from tested code. A model draft that uses another number or recommends another option is thrown away.

## Technical details

TypeScript on Node 22, no web framework, PGlite (Postgres in WebAssembly) for the relational model.

| File | What it does |
|---|---|
| `src/flow.ts` | Schema, signup, outbox publisher, at-least-once queue with a visibility timeout and dead-letter limit, billing and attribution consumers, failure injection |
| `src/sim.ts` | Seeded queueing simulation of the three designs: p50/p95/p99, Apdex (T = 500 ms), error rate, time to active, peak backlog |
| `src/rfc.ts` | The proposal, with its numbers filled from the simulation |
| `src/summary.ts` | Model call through a shared gateway, the check on the draft, and the fallback text |
| `src/server.ts` | HTTP routes |

The latency figures come from a model of the system (32 web slots, 40 queue workers, a 5 s client timeout), not from a load test of real services. The queue is a Postgres table that behaves like SQS: redelivery after 30 s, three tries, then dead-letter.

```bash
npm ci
npm run typecheck && npm test
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai npm start   # http://localhost:8080
```

Without `LLM_GATEWAY_URL`, or when the model does not answer, the summary is written by code and the page says so.
