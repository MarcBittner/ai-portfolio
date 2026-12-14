# tenant-scoped-event-api

A small multi-tenant back end for orders, in TypeScript on Node. Three companies share one API and one PostgreSQL database. Each caller signs in with a JWT that names its tenant, and that claim is the only source of the tenant for every query, every queue message and every ledger line.

**Live:** https://tenant-scoped-event-api.demo.tanglement.ai (made-up data, no sign-in; everything runs in memory).

## Try it in three minutes

1. **Sign in.** Pick a tenant and press *Get a token*. The page shows the claims: issuer, audience, tenant, scope, expiry.
2. **Create an order twice with the same Idempotency-Key.** The second call returns the same order with `idempotent-replay: true`, and only one order exists.
3. **Read another tenant's order.** Press *Read order 1 with this token*: the answer is 404, the same as for an id that does not exist. Then press *Change the tenant inside the token*: the signature no longer matches and the call is refused with 401.
4. **Run the worker.** Each order published an event. The worker posts three ledger lines for the order's own tenant. Pick the third tenant (no tax setup), send an order, then press *Run the worker* and *Wait 31 seconds* a few times: the event fails, is retried, and after three receives lands in that tenant's dead-letter queue. Other tenants cannot see it.
5. **Stored procedure moved to PostgreSQL.** The tax rule started as a SQL Server stored procedure. *Check the faithful port* compares the PostgreSQL function with the TypeScript port over 77 amount and rate pairs: no differences. *Check a port that truncates* shows the check catching a port that rounds down.
6. **Run every check.** Eleven isolation and token checks, each with the expected and actual result.

## Why it is built this way

- The tenant comes from the verified token and nowhere else. A `tenant_id` in the request body and an `x-tenant-id` header are ignored, and the tests prove it.
- A foreign id answers 404, not 403, so a caller cannot learn that another tenant's record exists.
- Tokens are checked for algorithm (only HS256, never `none`), signature, issuer, audience, expiry and a well-formed tenant claim. Scopes split read from write.
- The queue follows SQS semantics: a visibility timeout, a receive count, de-duplication ids and a dead-letter queue after three receives. The ledger insert is idempotent, so a redelivered message does not post twice.
- A migrated rule is only trusted after it is run against the old behaviour on a grid of inputs.

## Run it

```bash
cd projects/tenant-scoped-event-api
npm ci
npm test
npm start    # http://127.0.0.1:8080
```

## Technical details

- **Runtime.** Node 22 running TypeScript directly, no framework; `GET /health`. PostgreSQL is PGlite (in-process), so the demo needs no database server.
- **Isolation.** `src/service.ts` takes the tenant from verified claims and every SQL statement filters on it; the composite unique key `(tenant_id, idem_key)` scopes idempotency per tenant. A production version would add PostgreSQL row-level security as a second wall; this demo shows the application layer and tests it with probes (`GET /api/isolation`).
- **JWT.** `src/jwt.ts` implements HS256 with `node:crypto` and constant-time signature comparison. A real deployment would verify RS256 tokens against an OIDC provider's JWKS (for example Cognito); the claim checks are the same.
- **Queue.** `src/queue.ts` is an in-memory model of an SQS standard queue with a logical clock so retries can be shown in seconds instead of minutes.
- **Migration check.** `calc_tax` is `((amount * rate_bp + 5000) / 10000)` in integer arithmetic, which equals the legacy `ROUND(amount * rate / 10000.0, 0)` for positive amounts. Both are run for every pair in the grid.
- **Limits.** One process, one in-memory database, a demo signing key generated at start-up. Terraform, ECS or Lambda packaging and Cognito are not part of this demo.
