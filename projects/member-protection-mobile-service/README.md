# Member protection mobile service

Executives and their families turn up on people-search sites and breach lists, and each exposure needs someone to act. This is a small cloud-native service and phone-sized web app for that job: a member presses one button, the service checks five sources, and every real listing becomes one case the member can see on their phone. Raw emails and addresses are masked before they are stored.

Live: https://member-protection-mobile-service-demo.tanglement.ai

## Try it (about three minutes)

1. Open the page on a phone or a narrow window. The first screen says what it does.
2. Open **Scan** and press **Scan my exposure**. Five sources answer, three at a time, and two show a listing for Alice.
3. Press it again. The answer is served from cache and no new source calls are made.
4. Open **Alerts**: one case per listing, with severity and why.
5. Switch to **Analyst**, open **Ops**, press **Make it fail** on a source, then switch back to Alice and press **Force fresh scan**. The other sources still answer; after two failures that source is skipped for 30 seconds instead of slowing every scan.

## What it shows

- **End to end:** a React front end, a Node and TypeScript service and a SQL store, shipped as one container.
- **Performance and fault tolerance:** results cached for 60 seconds, simultaneous scans of one member share a single run, source calls are capped at three at once, and a circuit breaker isolates a failing source.
- **Event-driven reliability:** listings enter an event queue with idempotency keys, retries with backoff and a dead-letter queue, so a repeated scan never opens a duplicate case.
- **Security and privacy:** bearer-token roles, members confined to their own account, personal data masked and fingerprinted before storage, an audit trail of operator actions.
- **Tests:** the cache, single-flight, concurrency cap and breaker are tested with an injected clock (no sleeping), plus API tests over real HTTP.

## Run it

```
npm install
npm test
npm run web:build
npm start        # http://localhost:8080
```

Demo tokens: `demo-analyst`, `demo-alice`, `demo-bob` (sent as `Authorization: Bearer <token>`).

## Technical details

TypeScript on Node 22 (type stripping, no build step for the service), `node:sqlite` for storage, no runtime dependencies in the service. `src/scan.ts` holds the scanner (cache, single-flight, worker pool, breaker), `src/pipeline.ts` the ingest queue, worker tick and dead-letter replay, `src/classify.ts` the scoring, `src/redact.ts` masking, `src/app.ts` the routes and static hosting. The web app is React 18 with Vite in `web/`, built in the container image. Sources are simulated; storage is in memory unless `DB_PATH` is set, so a restart clears the demo data.
