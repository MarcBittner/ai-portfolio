# creator-sales-attribution-worker

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://creator-sales-attribution-worker-demo.tanglement.dev

![four sales set aside, one opened to show why](docs/screenshot.png)

A brand pays creators a share of the sales their codes and links bring in. When a creator asks "why was I not paid for that order?", someone has to answer. This service takes sales and refunds from a store, works out who earned each one, and keeps a readable history per order. A repeated message or a crashed program must never pay twice. The brands, creators and orders are invented.

## Try it

1. Press **Reset**, then **Send a day of sales**. The line under the buttons reads **33 events queued, 4 repeats ignored, 1 rejected.** Within about 20 seconds **Set aside** reads 4 and **Orders paid twice** reads 0.
2. Click order **ORD-1028** under **Orders (set aside first)**. **Order history** shows four attempts and the reason: @kettle.and.co has no commission rate for Winter cookware.
3. Press **Add the missing rate**, then **Replay set-aside events**. **Set aside** drops to 1 and the history ends with the commission and how it was worked out. The one left has an amount sent as text, which no replay can fix.
4. Press **Kill the worker mid-job**, then **Send a day of sales**. A line appears: **The worker was killed while handling ORD-2001**. Press the order number. A new worker process took the job over and the order was paid once.

## Why it is built this way

- The event and its job are saved in one transaction. An accepted event can never be left with nobody to work on it.
- A claim is committed on its own, with a time limit. If the worker dies, the limit runs out and another worker takes the job. `FOR UPDATE SKIP LOCKED` stops two workers taking the same one.
- The money, the job state and the history line are saved together. A crash before that save leaves none of them, and a unique key on order and entry type is the last guard against paying twice.
- The crediting rules are pure functions: events and facts go in, a decision comes out. They can be tested without a database, and every decision carries its reason in words.

## Technical details

- TypeScript on Node 22 (run directly, no build step), PostgreSQL 15 through `pg`, a plain HTML page. The web server and the background worker are separate processes.
- `POST /api/events` takes one sale or refund as JSON. Raw events are kept as `jsonb`; the ledger is append only and in whole cents.
- Retries wait 1.5, 3 and 6 seconds, then the job is set aside. A refund that arrives before its sale waits the same way.
- A creator code wins over a link click. A link click counts for 7 days.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: `node --test` for the rules, and against a real PostgreSQL for repeats, a worker dying before commit, two workers claiming at once, set aside and replay, and the API. Type checked with `tsc --noEmit`.
- Not included: sign-in, store signature checks on incoming events, payment to creators, schema migrations.

```sh
docker build -t creator-sales-attribution-worker . && docker run -p 8080:8080 creator-sales-attribution-worker
```
