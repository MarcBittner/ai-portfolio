# vendor-integration-hub

One versioned API in front of five outside identity and risk vendors: a business registry (KYB), an ID scan (KYC/IDV), sanctions screening (AML), device fraud and open-banking data. Each vendor has its own response shape and its own ways of failing. The hub maps every one of them to a single internal contract, so the product team never sees a vendor's format and a vendor can be swapped without touching callers.

**Live demo:** https://vendor-integration-hub-demo.tanglement.ai

## Try it (about 3 minutes)

1. Choose **Acme Freight LLC** and press **Run check**. Five vendors answer through one contract; the table shows decision, score, band and the evidence each adapter kept.
2. In the vendors panel set **sanctions-screen** to *down*, then run the check again. The event log shows retries with growing delays, the other four vendors still finish, and after four attempts the job lands in **Dead letters**. Set the vendor back to *ok* and press **Replay**: the check completes.
3. Pick **Poison Pill Ltd** (unsupported jurisdiction). A permanent vendor error is not retried; it goes straight to the dead-letter queue.
4. Press **Fire 60-check burst**. The bus accepts work up to its high watermark and refuses the rest with 503 and `Retry-After`; nothing already accepted is lost.
5. Press **Hit free key 8x**: the first five calls pass, the rest are 429 with `Retry-After`. The pro key does not trip.
6. Switch the version selector to **v1 (deprecated)** and run again: same result, older shape, `Deprecation` and `Link: rel="successor-version"` headers.

## What is real and what is simulated

- Real: the TypeScript service (Node 22, no runtime dependencies), the REST API with `/api/v1` and `/api/v2`, bearer keys, token-bucket rate limiting, `Idempotency-Key`, RFC 9457 problem responses, an OpenAPI stub at `/openapi.json`, the typed SDK in `sdk/client.ts` (retries 429 and 503 using `Retry-After`), the retry, dead-letter, circuit-breaker, bulkhead and backpressure logic, and the tests.
- Simulated: the five vendors. They are in-process functions that return a vendor-shaped payload and fail on demand; no real provider is called and no real person is checked.
- Stand-ins: the partitioned log with committed offsets plays the part of Kafka, and the key-value store with expiry (idempotency keys, rate-limit buckets) plays the part of Redis. They sit behind small interfaces (`EventBus`, `KeyValueStore`) so a real client can replace them. The demo does not run Kafka, Redis or PostgreSQL, and the state is in memory and resets on restart.

## Why it is built this way

- Adapters translate; the contract is the product. `Verification` is the one internal shape, `toV1` and `toV2` are the only two public views of it, so a vendor change touches one adapter and a version change touches one function. The contract test runs every adapter on every sample subject.
- Retries are non-blocking: a failed job is re-appended to its partition after an exponential, jittered delay, so one bad vendor does not hold up the jobs behind it.
- Permanent errors skip retries; exhausted retries go to a dead-letter queue that can be replayed, which is how an outage is recovered without losing a check.
- A breaker per vendor stops hammering a provider that is down; a bulkhead per vendor caps concurrent calls so one slow provider cannot use every worker.
- Backpressure is explicit: when lag reaches the high watermark the API says 503 and when to come back, rather than queueing without bound.

## Run locally

```bash
cd projects/vendor-integration-hub
npm install
npm test
npm start   # http://localhost:8080
```

```ts
import { VerificationClient } from "./sdk/client.ts";
const api = new VerificationClient({ baseUrl: "http://localhost:8080", apiKey: "demo-key-pro" });
const check = await api.createCheck({ name: "Acme Freight LLC", country: "US", type: "business" });
console.log((await api.waitFor(check.id)).status);
```

## Technical details

| Part | File |
|---|---|
| Vendor simulators and adapters (5 kinds) | `src/vendors.ts` |
| Internal contract, v1 and v2 views | `src/types.ts`, `src/contracts.ts` |
| Partitioned log, retry with backoff, dead letters, high watermark | `src/bus.ts` |
| Circuit breaker, bulkhead | `src/breaker.ts` |
| Orchestration of one check across vendors | `src/engine.ts` |
| Token bucket, key-value store with TTL | `src/kv.ts` |
| REST routes, auth, idempotency, problem responses | `src/api.ts` |
| Client SDK | `sdk/client.ts` |
| Tests (adapter contract, versions, auth, rate limit, idempotency, retry and replay, permanent errors, breaker, backpressure, SDK) | `test/hub.test.ts` |

Demo keys: `demo-key-free` (burst 5, 1 request/s) and `demo-key-pro` (burst 30, 10 requests/s). Container memory is capped at 128 MB.
