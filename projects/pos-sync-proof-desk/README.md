# pos-sync-proof-desk

![Scorecard, pipeline and checks after the guided path](docs/screenshot.png)

A working model of the data side of a beverage-inventory product for bar groups: point-of-sale exports come in three different shapes, run through a queue with retries and a dead-letter lane, pass data checks, and only then reach an operator digest. Each integration is marked **built** until it passes live proof checks on real-looking customer data, and only then **proven**.

**Live:** https://pos-sync-proof-desk.demo.tanglement.ai · all venues, sales and invoices are generated, nothing connects to a real POS.

## Try this (about three minutes)

1. **Sync Brass Rail Group.** One page retries after a provider 503, one tabline page lands in the dead-letter lane (it sends money as `$7.00`), one ringside page is held because its rows do not add up to the provider's total, and bad rows (voids, unknown SKUs) are quarantined with the rule that caught them.
2. **Fit tabline adapter.** The adapter learns the `$` format and the dead-letter page is redriven. Then **Replay** the group: zero new rows, so syncs are idempotent.
3. **Sync and replay the other two groups.** The scorecard moves from built to proven only when every criterion passes.
4. **Add invoice source**, then sync again. A new data source is one adapter; the queue, checks and digest are unchanged.

## What it shows

- **Built to proven.** Four criteria per integration: fits two customer groups, nothing stuck in dead-letter, replay adds zero duplicates, nothing bad in the store. The last one re-runs the checks over everything stored.
- **Fit to real data.** Real exports differ by customer: stale totals, voids, unmapped SKUs, future timestamps, money formats.
- **More sources.** Accounting and invoice feeds register next to POS adapters.
- **Pipelines behind every number.** A worker pool with a visibility-style retry, a dead-letter lane and held pages, plus a digest built only from rows that passed.

## Run it locally

```bash
cd projects/pos-sync-proof-desk
go test -race ./... && go run ./cmd/server   # http://localhost:8080
```

## Technical details

- Go 1.22, standard library only. The queue is an in-process channel with attempts and backoff, shaped so the worker body can move to AWS SQS by swapping the receive loop.
- `internal/posdesk/adapters.go`: one `Adapter` per source (`Parse(body, lenient)` returns rows and the provider-reported total). `checks.go`: per-row rules. `engine.go`: queue, workers, store keyed by row id, proof criteria, digest. `gen.go`: deterministic customer-group fixtures with seeded faults.
- State is in memory and resets on restart. API: `GET /api/state`, `POST /api/sync?group=&replay=`, `POST /api/fit?provider=`, `POST /api/source`, `POST /api/reset`.
