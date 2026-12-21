# Shared edge rate-limit lab

When one API runs on many servers, a customer's limit has to be shared by all of them, or it quietly multiplies. This lab shows the pieces a platform team puts in front of every service: a limit that holds across nodes, sign-in and permission checks, a cache that survives a stampede, and a plan for what happens when the shared store fails, measured against a 99.99% monthly uptime target.

Live: https://shared-edge-rate-limit-lab-demo.tanglement.ai (all customers, keys and traffic are made up)

## Try it (about 3 minutes)

1. **Run** step 1. A free-plan customer sends 60 requests across 3 nodes. Counting on each node separately lets through about three times the plan; one shared bucket stays inside it.
2. Run step 2. The store fails for 30 seconds. Failing closed turns it into 30 seconds of errors, 12% of what 99.99% allows in a month (259 seconds). Failing open ignores everyone's limit. The local fallback keeps both. Change the target to 99.999 and run again: closed is now over budget.
3. Run step 3. 200 requests hit an expired entry: a plain cache calls the origin 200 times, the single-flight cache once.
4. In step 4, pick the free key and send 15 at once. Ten pass, the rest get 429. Switch to the read-only key with the write box ticked for a 403, to the revoked or tampered key for a 401. Take the store down and send again under each policy.

## Why it is built this way

- **One small chain.** Trace, auth and limiting are separate pieces composed in order (`src/middleware.ts`), so a team adds a concern by adding one function, not by editing every service.
- **Atomic check-and-take.** The shared bucket does read, refill and take in a single operation, the shape a Redis script has, so concurrent nodes cannot both take the last token.
- **Failure policy is a setting, not an accident.** Each choice has a measured cost in errors or in unmetered traffic.
- **Tests include properties.** Random node counts and request counts must never exceed the plan.

## Limits

The store is an in-memory stand-in for Redis, the nodes are simulated in one process, and the clock in steps 1 and 2 is virtual so results repeat exactly. Keys are signed with a demo secret. This shows the logic, not a load test.

## Technical details

TypeScript on Node 22 with type stripping, no runtime dependencies.

| File | Role |
|---|---|
| `src/store.ts` | Shared token-bucket store with an outage switch |
| `src/limiter.ts` | Global limiter with fail-open, fail-closed and local fallback |
| `src/auth.ts` | Signed keys, scopes, revocation, plans |
| `src/middleware.ts` | Composable middleware chain |
| `src/cache.ts` | Single-flight cache |
| `src/budget.ts` | Error-budget arithmetic |
| `src/sim.ts` | Seeded scenarios behind steps 1 to 3 |

```bash
npm ci
npm run typecheck && npm test
PORT=8000 npm start
```
