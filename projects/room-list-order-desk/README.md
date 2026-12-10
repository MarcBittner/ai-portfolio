# room-list-order-desk

Turns a project's room list into purchase orders to several material suppliers, and keeps those orders correct when a supplier is flaky or prices change overnight.

**Live:** https://room-list-order-desk.demo.tanglement.ai

Someone fitting out a kitchen and a bathroom writes "85 sq ft porcelain floor tile 12x24 matte gray" or "3 pendant lights 12in". Each line has to become an exact product, in a whole number of boxes, ordered from whoever sells it, exactly once.

- **Search finds the product, code decides.** A line is *matched* only when one product has every property the line names. Two equal fits, a missing quantity or a material nobody carries send it to a person.
- **The model only advises.** For a doubtful line you can ask it to pick from that line's own shortlist. An answer outside the shortlist is thrown away, and a person still confirms.
- **Orders survive bad suppliers.** One purchase order per supplier, retried with growing waits under a fixed idempotency key, parked in a dead letter state after four tries, replayable.
- **Prices refresh nightly.** Bad feed rows are quarantined, an unsent order that rose more than 5% waits for approval, and running the same night twice changes nothing.

## Try it (about three minutes)

The page opens on a ten-line room list, already matched.

1. **Read the matches.** Look at why the pendant lights and the marble backsplash were not matched. Press **Ask the model** on one, then **Use this**.
2. **Press Build purchase orders**, then **Run nightly price job**. Three bad rows are quarantined and the tile and stone order is held because it got dearer. Approve it. **Run the same night again** does nothing.
3. **Press Send orders**, then **Advance time** a few times. One supplier times out, then accepts but drops the reply; the retry gets the same reference back, so there is no duplicate. Another stays down until its order reaches dead letter.
4. **Press Supplier is back: replay.**
5. **Run the labelled test set** at the bottom.

## Run it

```bash
npm install
npm test            # typecheck, build, unit and API tests
npm run eval        # matching accuracy; non-zero exit if any case fails
npm start           # http://localhost:8080 ; set LLM_GATEWAY_URL to enable the model
```

## Technical details

- **Stack:** TypeScript, Node.js 22, Express. One runtime dependency. Static page, no front-end build. One container, 192 MB, `GET /health`, listens on `$PORT`.
- **Search** (`search.ts`): an in-memory inverted index over product names and attributes, scored by inverse document frequency, filtered by a category read from the line.
- **Matching** (`roomlist.ts`): quantities and units by pattern; every property word on the line must be on the product. Tile gets 10% cut waste and plank 8%, rounded up to whole boxes.
- **Workflow** (`orders.ts`): states `draft → submitting → confirmed → shipped → delivered`, with `retry wait` (30, 60, 120 s), `dead letter` and `needs re-approval`. The supplier API is simulated and the clock is advanced by hand so retries can be watched.
- **Nightly job** (`pricejob.ts`): rejects unknown SKUs, non-positive prices and moves over 40%; applies each run date once; reprices only unsent orders.
- **Monitoring** (`app.ts`): one JSON log line per order transition and job run, counters at `/metrics`.
- **Eval** (`eval.ts`): 26 hand-labelled lines (16 matched, 7 for review, 3 not carried). It passes only if all are right and no wrong product is picked. The cases were written alongside the matching rules, so this guards against regressions and does not estimate accuracy on unseen lists.
- **Limits:** state is in memory and per browser session; one fixed catalog of 30 made-up products; a restart clears everything. A real service would keep orders in a database and run the job and retries from a queue.
