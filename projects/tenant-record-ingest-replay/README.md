# tenant-record-ingest-replay

**Live:** https://tenant-record-ingest-replay.demo.tanglement.ai

A multi-tenant ingestion service for patient lab results. When one customer sends a huge backfill, the others stay inside their latency target. Rows that cannot be trusted wait in quarantine. Everything is logged, so the store can be rebuilt exactly. All customers, patients and values are invented.

![A backfill lands and every customer stays inside target](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **One shared queue**: a 40,000-record backfill arrives and three of four customers miss their target. Press **A queue per customer**: everyone is inside target, and the backfill finishes about four seconds later.
2. In the quarantine table press **Fix this** on an unmapped code, then **Try a wrong rule**. A forgotten unit conversion is caught and cannot be approved.
3. Press **Ask the model**, read the checks, then **Approve and replay these rows**. Only that customer's held rows are released.
4. Try **Ask the model** on `SUGAR-3MO`, a name no synonym table knows. If the model guesses wrong, the values give it away.
5. Press **Rebuild the store from the log**: the checksum matches. Press **Resend the whole feed**: every record is recognised and nothing changes.
6. Press **Run the checks eval**.

## Why it is built this way

- **One customer cannot take the whole pool.** Each has its own queue, served in turn, with a cap on how many workers it may hold. The bulk customer has a looser target, so it can wait.
- **Log first, judge second.** A record is written down before it is validated, so a mapping fixed next week can still be applied to today's data.
- **Delivering twice is normal.** Records are keyed by customer, source id and version, so a resend is harmless.
- **The model proposes, code decides.** A proposed mapping is dry-run against the held values: allowed test code, matching name, correct unit conversion, possible values, typical middle value. The server checks again at approval.
- **A fix stays with its customer.** The same local code can mean different things at two clinics, and the customer in a rule comes from the data, never from the model.

## Run it

```bash
cd projects/tenant-record-ingest-replay
go run ./cmd/ingest          # http://127.0.0.1:8080
go test -race ./...
go run ./cmd/ingest eval     # checker accuracy by kind of rule, exit 1 on any miss
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the model on. Without it, a synonym table proposes and the page says so.

## Technical details

| Piece | File |
|---|---|
| Virtual-time worker pool: shared FIFO against per-customer queues with a concurrency cap | `internal/sched/sched.go` |
| Validation, quarantine, append-only log, replay, checksum | `internal/ingest/ingest.go` |
| Model and synonym-table proposals, rule checks, labelled eval | `internal/mapper/mapper.go` |
| HTTP API, one isolated pipeline per visitor | `internal/server/server.go` |

Go standard library only, one static binary, distroless container.

Limits: latency figures come from a seeded simulation of the scheduler, not from load on real infrastructure. The log and store are in memory; a production version would put the log in a durable stream and the store in a database. Five lab tests stand in for a full terminology service, and the eval scores the checker, not the model.
