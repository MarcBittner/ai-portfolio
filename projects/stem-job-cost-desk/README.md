# stem-job-cost-desk

A producer asks an AI service to split a track into stems. This demo shows the engineering under that request: the job runs as
durable steps on a queue, survives a lost GPU worker without billing twice, is safe to resubmit, serves the audio the way a
global player needs it, and ends every request with an exact cost line.

**Live:** https://stem-job-cost-desk.demo.tanglement.ai (audio is generated in code; no GPU is used and nobody is billed)

## Try it

About three minutes.

1. **Separate Night Drive into 4 stems.** Watch the four steps (enqueue, infer, store, publish) turn green and the cost lines appear. Play a stem.
2. **Send the last request again.** The same Idempotency-Key returns the same job. Nothing re-runs and nothing is billed again.
3. **Separate Glass Hats, GPU worker dies mid-run.** The first attempt fails and bills one wasted GPU second. The retry skips the finished steps and bills only what it ran.
4. **Probe delivery headers.** A full GET, a byte-range GET (206) and a conditional GET (304) on the same stem. The stem is immutable and cacheable for a year.
5. **Cost per request.** The table at the bottom sums the ledger in SQL and prints cost per completed job.

## Why it is built this way

- **One schema, no hidden state.** `jobs`, `steps`, `ledger` and `deliveries` are plain Postgres tables with Drizzle. `jobs.idem_key` is unique; `steps` is keyed by (job, step); `ledger` is unique by (job, kind, ref). The database, not application code, makes a duplicate charge impossible.
- **Retry without repeating.** A step is recorded and its charges written in one transaction. A retry reads the steps table and skips what is done.
- **Per-request cost is data.** Every GPU second, queue message, object write and read is a ledger row in integer micro-dollars from a visible rate card, so cost per job is one `GROUP BY`.
- **Delivery is part of the product.** Stems are served with `Accept-Ranges`, a content hash ETag, `If-None-Match` support and `Cache-Control: immutable`, so scrubbing in a player and repeat plays cost almost nothing.
- **Honest labels.** The "GPU inference" is a deterministic synthesiser; the rate card is an assumption written in `src/cost.ts`.

## Technical details

- Stack: TypeScript end to end, Hono (Bun runtime), React 19, Drizzle ORM, PostgreSQL via PGlite (in process, seeded snapshot baked into the image), Zod.
- The queue, workflow and object store are in-process stand-ins for Cloudflare Queues, Workflows and R2. The step runner (`src/pipeline.ts`) keeps the same contract: at-least-once execution made idempotent by durable step records.
- Routes: `POST /api/jobs` (requires `Idempotency-Key`), `GET /api/jobs`, `GET /api/jobs/:id`, `GET /api/cost`, `GET /audio/:track/:stem.wav`, `GET /health`.
- Strict Content-Security-Policy with no inline script or style.
- Tests: `bun test` (pricing, WAV and Range parsing, idempotency, retry billing, HTTP delivery); `bun run typecheck`.
