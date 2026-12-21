# Real-time wager API load lab

A small Java service that takes money on prices that change every second, for many people at once, and must never lose or double a debit. It shows the parts a backend owner has to get right: an idempotent wager API, stale-price handling, a per-account rate limit, a lock design that does not make two customers wait on each other, and a load run that gates a release on measured numbers. The data is synthetic.

Live: https://realtime-wager-api-load-lab-demo.tanglement.ai

## Try it (about 3 minutes)

1. **Place a wager.** The page lists live odds; the server moves a price every 1.5 s. Click a price. If it moved while you were clicking you get a 409 with the current price and nothing is debited.
2. **Retry storm.** One wager is sent 200 times at once, the way a phone retries on a bad network. One is accepted, 199 are replays, and the account is debited once.
3. **Rate limit.** 40 rapid wagers on one account: 20 pass, 20 get 429, and one second later 10 more pass. The clock is injected, so the answer is the same every run.
4. **Load run and release bar.** The same generated requests (with retries and stale prices mixed in) go through two designs, a lock per account stripe and one global lock. Both must produce exactly the expected accepted, replayed and rejected counts and keep every cent; the bar also needs p99 under 5 ms. The page prints both designs side by side, whatever the numbers are.
5. **Design section.** Four decisions, each tied to the test that fails if it is broken, the workstream breakdown, and a first-responder runbook.

## Why it is built this way

- Money is integer cents and odds are integer thousandths, so a parallel run and a serial run agree to the last cent.
- The idempotency key is checked before the rate limiter and before any debit, so a retry costs the account nothing.
- A wager carries the price the customer saw; the server never re-prices silently.
- The conservation check (balances plus stakes equal the starting total) runs under concurrent load, so a lost or doubled debit fails it.

## Technical details

- Java 21, JDK only: `com.sun.net.httpserver` on virtual threads, a small flat-JSON reader, no framework or database. State is in memory and rebuilt from a seed.
- `Engine` is the ledger: HMAC-SHA256 account tokens, 64 lock stripes keyed by account, immutable odds snapshots swapped through an `AtomicReference`, a token bucket per account. `Load` generates the request set and runs it on platform threads, recording per-call latency. `Server` adds a latency histogram and status counts.
- In production this maps to a distributed store with per-account partitioning and a message log for the feed; the demo keeps the same invariants in one process.
- Endpoints: `GET /health`, `/api/odds`, `/api/account`, `/api/invariants`, `/api/metrics`, `/api/design`, `POST /api/token`, `/api/wagers`, `/api/storm`, `/api/burst`, `/api/load`.
- Tests: `src/test/java/lab/Tests.java` (dependency-free) runs inside `docker build` and in the `projects-ci` job. Run locally: `javac -d out $(find src/main/java -name '*.java') && cp src/main/resources/* out/ && javac -cp out -d out-test src/test/java/lab/Tests.java && java -cp out:out-test lab.Tests`.
- Deploy: `Dockerfile` (temurin 21, non-root, `-Xmx140m`, `$PORT`), `oracle.conf` 256 MB.
