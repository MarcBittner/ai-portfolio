# Ingest Desk: events in, answers out

Independent portfolio demo built for Databuddy; not affiliated with Databuddy and not their product.

A working miniature of the loop an analytics product runs, built for the Databuddy founding engineer posting. A fictional notes app, Lumen Notes, sends cookieless events to an ingestion API. They are validated, de-duplicated and rate limited, written in batches to a sorted warehouse with rollups, compared with each metric's own normal, and when something breaks the app says what changed, who it affects, why, and what to do.

**Live:** https://databuddy-demo.demo.tanglement.ai (all data is synthetic and generated in code; nothing is sent anywhere, the Slack post is simulated)

## Why this fits Databuddy

The posting asks for end-to-end features across the dashboard, API, ingestion and warehouse, with judgment on SQL, APIs and performance, small PRs and deleted complexity, and a nice-to-have in ClickHouse, high-volume ingestion and cookieless analytics. This demo is that stack in miniature:

- **Ingestion and reliability.** `POST /api/collect` takes batches, rejects bad events with a reason each, drops bots and Do-Not-Track, absorbs retried ids, rate limits per site with `429` and `Retry-After`, and flushes to the warehouse in one transaction per batch. Its own latency, SLO and error budget are measured live.
- **Query performance.** One dashboard question is run three ways with the SQL and the engine's query plan on screen: a read that hides the sort key, a range read on it, and a rollup. Same answer, about 180 times less time.
- **Privacy.** No cookies and no stored IP. The visitor id is a hash of a daily-rotating salt, the site, a truncated IP and the user agent.
- **Product question to production.** One schema, API, UI and observability path, in about 1,400 lines of TypeScript.
- **"What changed, who, why, what to do."** The detector baselines every metric and every device and release slice on its own history. It finds a broken release hitting one browser, ties it to the deploy and the error message, explains a Hacker News traffic spike as benign, offers a targeted flag change, applies it, and shows the recovery.

## Try it

About three minutes; the page has the same guided walk.

1. **Investigation.** An incident is open. On the chart, switch to "Signups, iOS Safari only": the all-traffic signup rate moved by less than its noise, the slice moved by eleven standard deviations.
2. **Apply the fix**: turn the checkout flag off for iOS Safari only, then advance the demo clock 3 hours. The incident resolves. Reset demo starts over.
3. **Ingestion.** Send a normal pageview, then the same event again (one stored, one duplicate). Try the crawler, Do-Not-Track, old timestamp and malformed cases. Derive cookieless ids and see them change by day and by site.
4. **Burst test.** 30,000 events in parallel batches, with 15% of responses "lost" and resent. The stored count must equal the unique ids sent.
5. **Query speed.** Run the three queries and compare plans and timings.
6. **Reliability.** The SLO and per-route latency the burst just used.

## Technical details

- Stack: TypeScript, Bun, Elysia (API), Drizzle ORM (sites, flags, deploys), SQLite (`bun:sqlite`) as the warehouse, React 19 with hand-drawn SVG charts. No charting or state library.
- Warehouse: `events` is `WITHOUT ROWID` with primary key `(site, ts, id)`, which stores rows in that order the way a ClickHouse `ORDER BY` does. Four rollup tables (`r_total`, `r_country`, `r_ref`, `r_dev_rel`) are written in the same transaction as the raw rows, like materialized views. Sessions are counted as the sum of a 0/1 `session start` column so every rollup stays additive. The same schema as ClickHouse DDL is on the "How it is built" tab.
- Detection (`src/detect.ts`): expected value is the median of the same hour of day over the previous 7 days; spread is the larger of the median absolute deviation and the metric's sampling noise (Poisson for counts, binomial for rates). Episodes are runs of hours at least 4 sigma out. Attribution compares each slice's signups with its own history times its current sessions; a slice counts as a cause only at z of -3 or lower. A slice with no history (a new release) borrows its device's baseline. Every number in the alert is a query result; there is no model in the loop.
- Routes: `POST /api/collect`, `GET /api/event`, `GET /api/series`, `GET /api/investigate`, `POST /api/flags/apply`, `POST /api/sim/advance`, `POST /api/sim/reset`, `GET /api/perf`, `POST /api/privacy/derive`, `GET /api/ingest/stats`, `POST /api/ingest/verify`, `POST /api/slack/post`, `GET /health`.
- Demo clock: fixed at Fri 2026-12-11 17:00 UTC with 14 days of seeded history (about 347,000 events, seeded in about a second at start). Advancing it generates new hours with the current flag state. Reset deletes everything after the seed point.
- Security headers: strict Content-Security-Policy with no inline script or style.
- Tests: `bun test` (rollups equal the raw table, plan assertions, validation and dedupe, bot and DNT, rate limit, visitor id rotation, the detector finds the injected incident in the right slice, calls the traffic spike benign, raises no alarm on a quiet day, resolves after the fix, reset is exact); `bun run typecheck`.

## Trade-offs and what is simulated

- The warehouse is SQLite, not ClickHouse, so the demo runs as one container with no services. Sort key, range read and rollup behave the same way, the absolute timings do not transfer.
- Dedupe, the rate limiter and the write queue are in process. In production they are Redis (SET NX with a TTL, a Lua token bucket, a stream) so every API instance shares them.
- The dashboard is a React single page; the data contracts carry over to Next.js unchanged.
- The rollups move work to the write path: one event is one row plus four upserts. Questions no rollup covers fall back to a range read on the sorted table.
- Idempotency is a 10 minute window plus the primary key. A retry with a different timestamp after the window would double count, so an SDK must resend the original timestamp.
- Events older than 24 hours are rejected rather than rewriting hours that dashboards and alerts already used.
- The all-traffic signup rate does not alert on this incident. That is deliberate and shown: it is why detection runs per slice.
- The sandbox is shared: everyone sees the same data, and Reset demo restores it.

## Run locally

```
bun install
bun run build && bun src/server.ts   # PORT, default 8080
```
