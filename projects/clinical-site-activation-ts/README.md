# clinical-site-activation-ts

Live demo: https://clinical-site-activation-ts.demo.tanglement.ai

A research study cannot enrol anyone until each site has a signed contract, an ethics (IRB) approval, trained staff and working equipment. This app tracks 24 sites through that pipeline and lets a coordinator book screening visits once a site is active. Every rule that matters is enforced by the API, not by the screen.

## Try it (two minutes)

1. Open **Site pipeline**, filter to *training*. Site 3 is one step from going live. Press **→ active**: refused with `checklist_incomplete`, naming the two missing items.
2. Tick *staff trained* and *equipment ready* (each tick is a versioned write), then press **→ active**. It works.
3. Press **edit from another tab** on that row, then try any change: `version_conflict` (409). Someone else changed the site; the screen reloads the current copy. Nothing was overwritten.
4. Open **Book a visit**. Book site 1 for tomorrow. Press **Book visit** again with the same key: `200 replayed`, same visit, no duplicate. A third booking on a two-seat day gives `day_full`. A planned site gives `site_not_active`.
5. Switch to **viewer**: reads work, every write is a 403.
6. Open **Operations**: build sha, database latency, migration state, p50/p95 per route, and the audit trail of what you just did.

## What it shows

| Need | Where |
|---|---|
| Full-stack TypeScript: React front end, Node API, PostgreSQL | `web/app.tsx`, `src/server.ts`, `src/db.ts` |
| Functional-first style: pure transition rules, data in and out, no classes in the domain | `src/rules.ts` |
| Secure, scalable API | bearer roles, input validation, parameterised SQL, 8 KB body cap, per-client rate limit, security headers, keyset pagination, `If-Match` optimistic concurrency, `Idempotency-Key` on writes, one transaction with a row lock for booking |
| Data model that follows the domain | `studies`, `sites`, `site_checklist`, `visits`, `audit_log`; numbered additive migrations in `src/db.ts` |
| Production support | `/health` and `/ready` probes, one JSON log line per request, route latency and migration state on `/api/ops`, audit trail |
| AWS and CI/CD | `deploy/aws/template.yaml` (ECS Fargate behind a load balancer, RDS PostgreSQL, rollback circuit breaker) and `deploy/aws/pipeline.md` |

## Technical details

- Node 22 runs the TypeScript directly (no build step for the server); React 18 bundled with esbuild.
- The database is a real PostgreSQL server started inside the container (`start.sh`) and reached with the `pg` driver; on AWS the same code reads `PGHOST`, `PGUSER`, `PGPASSWORD` from the task definition and talks to RDS. The CloudFormation template is a reference that has not been deployed here. Without any database settings the app falls back to an in-process PostgreSQL (PGlite) so `npm test` runs anywhere; CI runs the tests against a real server.
- Each start drops and reseeds the `public` schema, so the demo always begins from the same 24 sites.
- Tokens `demo-coordinator` and `demo-viewer` stand in for a real identity provider.
- State is shared by all visitors; a coordinator can `POST /api/reset` to reseed.
- Tests (`npm test`) start the real server and call it over HTTP: auth, pagination, checklist gates, 409 and 428, idempotent replay, capacity under 8 concurrent bookings, input validation, injection strings, the rate limiter, ops output.
- Run locally: `npm install && npm run build:web && npm start`, then open http://localhost:8080.
