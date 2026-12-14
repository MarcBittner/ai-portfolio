# graph-token-audit-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Go 1.23+](https://img.shields.io/badge/go-1.23+-00ADD8.svg)](https://go.dev)
[![go vet + gofmt](https://img.shields.io/badge/lint-vet%20%2B%20gofmt-00ADD8.svg)](https://pkg.go.dev/cmd/vet)

![graph token audit desk](docs/screenshot.png)

Fine-grained API tokens for a GraphQL graph platform, with the audit trail and usage telemetry an enterprise customer expects: mint role-scoped tokens per graph variant, verify them (cross-variant replay is denied), and read a hash-chained audit log in which every mint and verify is recorded and any edit to a record is detected.

**Live:** https://graph-token-audit-desk.demo.tanglement.ai. Synthetic sample data; no real credentials.

## Why this fits a trust and telemetry role

- Identity and access: role templates become scoped tokens (HS256 JWT on an open-source token library), with TTL clamps and a grant-risk linter for least privilege.
- Audit logging: append-only, hash-chained records of who minted or verified what, with a one-click tamper check.
- Telemetry on the security path: every decision lands in one stream you can chart and alert on.
- Reliability: an adversarial breaker suite forges, downgrades, tampers, replays and expires tokens against the public verify path, and a Go test suite pins the behaviour.

## Try this

1. Open the live demo and mint a token from the `publisher` role for `room-alpha` (read "room" as a graph variant).
2. Verify it, then verify it against a different room: the replay is denied.
3. Open the audit log: both decisions are there, chained by hash. Press "Tamper with a record" to see verification fail at the edited entry.
4. Run the breaker suite and read the block rate.

## Architecture

- Go service; `internal/token` mints and verifies, `internal/audit` keeps the hash-chained log, `internal/adversary` attacks the verify path.
- `GET /audit` returns the log with a chain check; `POST /audit/tamper` edits a copy and reports whether the check caught it.
- Linter explanation is optional LLM text; it never changes a verdict.

## Run locally

```bash
cd projects/graph-token-audit-desk
./run.sh demo      # offline: mint, verify, breaker, lint
./run.sh serve     # http://127.0.0.1:8080
./run.sh test      # go test ./...
```

## Tests

Go test suite (`go test ./...`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
