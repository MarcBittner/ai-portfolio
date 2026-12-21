# returns-event-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

When a shopper sends something back, several systems each see one piece of it: the portal creates the return, a drop-off kiosk scans the parcel, a carrier collects it, a warehouse receives it, and a payments job refunds it. Each system retries, delivers late, and occasionally sends something wrong. This demo is the backend service that sits under all of them. It applies every event exactly once, works out where each return is, finds the returns that have stopped moving, and produces the roll-ups operations and analytics ask for.

**Live:** https://returns-event-pipeline-demo.tanglement.ai (invented data, no sign-in)

## Try it in three minutes

1. Press **Load the feed**. 400 returns across 12 drop-off locations arrive as about 2,000 events, with duplicates, late deliveries and bad events mixed in. Section 2 shows where every event went and why the rejected ones were refused.
2. Press **Send the same feed again**. Nothing new is applied: every event is a duplicate, a conflict or a repeat rejection.
3. Read **Returns that stopped moving**. Four rules (dropped but not collected in 48 h, collected but not received in 7 days, received but not refunded in 72 h, created but never dropped off in 14 days) list each return, how long it has waited and what to do.
4. Press **Rebuild from the log in reverse order**. State is rebuilt from the accepted events in the opposite order and the two digests match, so arrival order does not matter.
5. Press **Measure ingest speed**, then read the **Design review** table: scale, reliability and security questions with the answer and where to check it.
6. Send your own events at the bottom: a kiosk issuing a refund is refused, and the same id with a different time is flagged as a conflict.

## Why it is built this way

- **One idempotency key.** An event is identified by its source and its id. The same pair with the same content is a duplicate and does nothing; the same pair with different content is a conflict that goes to a dead-letter list instead of overwriting.
- **Order does not matter.** A return's status is its highest stage reached, and each stage keeps its earliest timestamp. A late scan fills a gap and never moves a return backwards.
- **Sources are trusted only for their own events.** A kiosk cannot report a refund. Bodies, batches, field lengths and timestamps are bounded.
- **Stuck-return rules are data,** with a limit and a next action each, so changing a limit is a one-line reviewed change.
- **The SQL is written down.** `sql/schema.sql` and `sql/queries.sql` hold the PostgreSQL form of the same logic: a primary key on `(source, event_id)`, `ON CONFLICT DO NOTHING` intake, `LEAST()` upserts, and the stuck and roll-up queries.

## Technical details

- Go 1.22, standard library only, one static binary in a distroless non-root image. Run: `go run ./cmd/retpipe`, then open http://localhost:8080. Gate: `go test ./...` and `go run ./cmd/retpipe eval`, which plants duplicates, conflicts, bad events, delayed deliveries and four kinds of stuck return in a deterministic feed and fails if the pipeline's counts differ from what was planted, if a resend changes state, or if a reverse-order replay gives a different digest.
- API: `POST /api/feed`, `POST /api/events` (JSON array, at most 5,000 events and 1 MiB), `GET /api/state`, `/api/stuck`, `/api/rollups`, `/api/dead`, `/api/returns/{id}`, `/api/replay`, `POST /api/bench`, `GET /api/design`, `GET /metrics` (Prometheus text), `GET /health`, `POST /api/reset`.
- Limits: state is in memory and resets on restart. The PostgreSQL files are the intended storage shape and are not executed by this demo or by CI. There is no queue consumer: events arrive over HTTP. The feed is synthetic and its clock is fixed at 2026-12-14 12:00 UTC so every run gives the same numbers.

| Path | What it holds |
|---|---|
| `internal/rpipe/pipe.go` | validation, idempotent apply, return state, replay |
| `internal/rpipe/analytics.go` | stuck-return rules and roll-ups |
| `internal/rpipe/feed.go` | the deterministic sample feed and what it plants |
| `internal/rpipe/eval.go` | the scenario used by `eval` and the tests, and the ingest benchmark |
| `internal/rpipe/server.go` | HTTP API and the design-review answers |
| `sql/` | PostgreSQL schema and queries |
| `cmd/retpipe/web/index.html` | the page |
