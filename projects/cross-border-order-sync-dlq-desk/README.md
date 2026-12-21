# Cross-border order sync desk

An online store sends orders to a shipping platform, and the platform has to book each one with a carrier. Carriers time out, say "try later", book the parcel and then lose the reply, or reject a customs code. This app shows what a service must do so every order is booked once, nothing is lost, and the tracking page still tells the truth when updates arrive in the wrong order.
**Live:** https://cross-border-order-sync-dlq-desk-demo.tanglement.ai (invented orders, no sign-in)


## Try it (about three minutes)

1. **Receive 5 orders.** Each arrives as a webhook with an `Idempotency-Key` and becomes one queued job.
2. **Re-send SO-1001.** The same key is acknowledged and nothing is queued twice.
3. **Run the worker.** Five carriers behave five ways; read the attempt log:
   - one is overloaded twice, then books after 2 s and 4 s waits;
   - one books the parcel and then times out, and the retry returns the same booking instead of making a second one;
   - one never answers and goes to the dead-letter queue after five attempts;
   - one rejects a customs code with a 422, which is not worth retrying, so it goes straight to the dead-letter queue.
4. **Replay the rejected order** from the dead-letter queue with the corrected code `6109.10`; it books.
5. **Send tracking events.** Four events arrive late, out of order and one twice. The shipment document ends at "delivered" with events in order, and the duplicate is dropped.

## Why it is built this way

- Idempotency is a key checked before the job is created, so a retrying sender cannot create two jobs, and the same key goes to the carrier so a retry cannot create two bookings.
- Retries use doubling delays and a hard attempt limit; errors that cannot succeed skip them.
- A dead letter is kept with its reason and can be replayed after a fix.
- Tracking is a document per shipment, ordered by the carrier's sequence number, and never moves backwards.
- A virtual clock makes the retry timing visible and the tests instant.

## Technical details

- Backend: Node.js 22, Express and TypeScript. Frontend: React and Vite, served by the same process. Tests: `node --test` on the engine and the HTTP routes.
- Storage is in process memory, one isolated state per browser session. The roles map onto a real deployment as follows: the job and idempotency-key tables are PostgreSQL (unique index on the key), the tracking documents are Firestore documents, and the event rollup is the query a ClickHouse or BigQuery table would answer (`SELECT carrier, status, count() ... GROUP BY carrier, status`). No cloud service is called.
- The carriers are simulated and deterministic. No model is involved.
- Routes: `POST /api/webhooks/orders`, `POST /api/worker/drain`, `POST /api/dlq/:jobId/replay`, `POST /api/tracking/:shipmentId`, `GET /api/state`, `GET /health`.
- Run: `npm ci && npm test && npm run build && npm start` (port 8080, or `PORT`).
