# edge-service-core-lab

The layer every API service in a busy platform needs in front of it, built once and shared: who is calling (API keys and an IAM-style policy), how much they may call (a rate limit that holds across every server, not per server), not asking the backend twice for the same answer (a cache that survives a stampede and a dead backend), and proof the service stays inside a 99.99% monthly uptime budget. A conformance suite lets any new service prove it has all of that before it ships.

**Live demo:** https://edge-service-core-lab-demo.tanglement.ai

## Try it (about 3 minutes)

1. **Call the API.** Press "Pro key: look up flatiron". The result lists each layer (authenticate, authorize, rate-limit, cache + handler), what it decided and its own time. Press the same call again: the cache answers. Then try no key (401), the free key exporting (403, default deny) and the pro key on a restricted place (403, explicit deny).
2. **Rate limit across servers.** "Burst 30 calls, free key" sends 30 at once through three servers sharing one counter: 5 pass, 25 get 429, spread over node-1 to node-3. "Why shared" replays 300 calls over 4 servers against a limit of 100: per-server counters let all 300 through, the shared counter lets 100.
3. **Cache and a failing backend.** The burst's 30 calls for 3 places cost 3 backend calls. Take the backend down: a new place returns a clean 503, while a place already cached still answers.
4. **Conformance suite.** Runs 11 checks against a fresh instance of the chain (401, 403, 429 with Retry-After, tenant isolation, cache hit, single-flight).
5. **Error budget.** 99.99% over 30 days is 259.2 seconds. Edit the incidents and the 5-minute and 1-hour error ratios to see what is left and whether the multi-window burn-rate rule pages the on-call.

## What is real and what is simulated

- Real: the middleware chain, sliding-window limiter, hashed API-key lookup, policy engine (explicit deny wins, default deny), signed expiring tokens, read-through cache with single-flight and stale-while-revalidate, burn-rate math, the conformance runner, `/metrics`.
- Simulated: the three "servers" are three limiter instances in one process sharing one in-memory counter store, standing in for a Redis-style shared store; the geocode backend is a deterministic 60 ms hash. No LLM is involved.

## Technical details

TypeScript on Node 22 with no runtime dependencies (types are stripped by Node itself). `src/limiter.ts` (sliding window counter with weighted previous window, injectable clock), `src/auth.ts`, `src/cache.ts`, `src/middleware.ts` (compose with per-step outcome and own-time), `src/slo.ts` (14.4x over 1 h and 5 min as the page rule), `src/conformance.ts`, `src/app.ts` (the chain), `src/server.ts`. Tests: `npm test` (node:test); the Docker build runs typecheck and tests before the runtime image.

```bash
cd projects/edge-service-core-lab && npm install && npm test && npm start
```
