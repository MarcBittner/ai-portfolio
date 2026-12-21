# delivery-integration-webhook-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178c6)
![Node](https://img.shields.io/badge/Node-22-339933)
![React](https://img.shields.io/badge/React-18-61dafb)

An integration console for a delivery platform that enterprise retailers call from their own systems. The retailer creates deliveries through a REST API, receives signed webhooks, and has to keep working when the customer's endpoint is down or a request is retried. This demo shows the API, the webhook contract, the retry and dead-letter path, and the go-live checklist that the integration lead runs with Product, Customer Success, and customer engineering.

**Live:** https://delivery-integration-webhook-console-demo.tanglement.ai (made-up data, no sign-in; the customer endpoint is simulated inside the service).

## Try it (about four minutes)

1. **Subscribe the customer endpoint.** Press **Create endpoint**. The signing secret is shown once, then only a masked preview. Both event types, `delivery.created` and `delivery.status_changed`, are subscribed.
2. **Create a delivery twice.** Press **Create delivery** (HTTP 201), then **Send the same request again**. The second call is HTTP 200 with `replayed: true` and the same delivery id; the deliveries stored count stays at one. Press **Same key, different body**: HTTP 409 `idempotency_key_reuse`.
3. **Verify the webhook signature.** The event from step 2 was sent with `X-Delivery-Signature: t=<unix seconds>,v1=<hex>`. Press **Verify genuine signature**: valid. Press **Verify a tampered body**: rejected with `signature_mismatch`. Press **Advance 10m**, then verify again: rejected with `timestamp_out_of_tolerance` (the tolerance is 300 seconds).
4. **Break the customer endpoint.** Press **Take customer endpoint down (503)**, then **Create delivery**. The event fails its first attempt and waits 30 seconds. Press **Advance 30s**: second attempt fails, next wait is 120 seconds. Press **Advance 2m**: third attempt fails and the event moves to `dead_letter`. Bring the endpoint back up and press **Replay from dead-letter**: it delivers on attempt 4. Press **Resend (dedupe check)**: the receiver answers 200 and marks it a duplicate, because the event id is unchanged.
5. **Move a delivery through its statuses.** Press **accepted**, **en_route**, **delivered**; each emits a `delivery.status_changed` webhook. Press **try skipping to delivered (409)** on a new delivery to see an invalid transition refused.
6. **Run the go-live board.** Sign off the ten scoping, build, and launch items. The gate stays **BLOCKED** until every owner has signed, then reports **READY FOR GO-LIVE**.
7. **Read the contract.** The API reference lists every route from the OpenAPI 3.1 document at `/openapi.json`, including the signature header, retry schedule, and error shape.

## Why it is built this way

- **Tenants come from the API key and nowhere else.** Deliveries, endpoints, and webhook events are filtered by the tenant of the verified key. A delivery owned by another tenant answers 404, not 403; a read-only key cannot create deliveries.
- **Idempotency is stored, not guessed.** The key is scoped per tenant and paired with a hash of the validated body. The same key and body return the stored original response; the same key with a different body is a 409.
- **Webhooks are signed over the exact bytes sent.** The HMAC-SHA256 covers `<timestamp>.<raw body>`, the comparison is constant-time, and old timestamps are rejected so a captured request cannot be replayed later.
- **Failures are a schedule, not an exception.** A non-2xx answer or an unreachable endpoint schedules the next attempt from the backoff table. After the last attempt the event lands in the dead-letter queue and waits for a person to replay it.
- **Consumers get one event id across retries.** `X-Delivery-Event-Id` does not change between attempts, so the retailer can de-duplicate; the demo receiver shows that happening.
- **Go-live is a gate.** Scoping, build, and launch items have owners in Product, Customer Success, and customer engineering, and the launch state is all-or-nothing.

## Run it

```bash
npm ci
npm run build && npm start      # http://localhost:8080
npm test
```

## Technical details

TypeScript on Node 22, a React page bundled by esbuild, and no runtime dependencies. State is in memory, with a logical clock so retry and signature-expiry steps can be shown without waiting.

| File | What it holds |
|---|---|
| `src/integration.ts` | tenants and scopes, deliveries and status rules, idempotency store, webhook signing and verification, retry scheduler, dead-letter queue, simulated receiver, go-live board |
| `src/app.ts` | HTTP routes under `/v1`, `/api`, `/health` and `/openapi.json` |
| `src/openapi.ts` | the OpenAPI 3.1 contract and webhook description |
| `web/main.tsx` | the guided console |

Limits: one process, in-memory state, a simulated customer endpoint, and fixed demo API keys. A production deployment would add PostgreSQL, a queue, key storage, and real outbound HTTP with per-endpoint circuit breaking.
