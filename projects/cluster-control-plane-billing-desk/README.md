# cluster-control-plane-billing-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

The control plane of a managed database service, in one small Go program: customers create and resize clusters, releases move from preprod to prod behind a safety gate, and usage flows from metering events to an invoice that can be audited.

**Live:** see the link in the repository list. All data is synthetic; nothing touches a cloud account or a payment service.

## Try it in three minutes

1. **Clusters.** Press *Create cluster*, then press it again with the same key. The second call returns the first cluster (`Idempotent-Replay: true`); change the size but keep the key and the API answers 409. Press *Advance 1 hour* and the cluster comes up. Resize it and the config revision goes up.
2. **Release promotion.** Promote freight `f-3` (app 1.5.1, config r14) to preprod and advance two hours. Promoting it to prod is refused: its error rate is 4.2% against a 1% limit. Roll preprod back. Freight `f-2` soaks clean and passes.
3. **Usage billing.** Each hour the running clusters emit compute and storage events. Press *Replay last batch* (a data plane retrying after a timeout) and *Send orphan event* (an event for a cluster that does not exist). The relay drops the replay, dead-letters the orphan, and the invoice total does not move. The audit line shows received = accepted + duplicate + rejected.

## Why it is built this way

- Cluster creation is retried by clients, so it takes an `Idempotency-Key`: same key and body replays, same key with a different body conflicts.
- Production only accepts freight (an app version plus a config revision, promoted together) that has soaked in preprod and stayed under the error limit. A refusal says which rule failed, and rollback is one call.
- Metering events carry a stable id, so a retry cannot bill twice. Money is integer micro-dollars; the invoice is rebuilt from accepted events and checked against the relay's counts.
- A cluster is billed only for hours it was running, and a resize changes the billed node count from the next hour.
- Each browser gets its own copy (200 at most) so one visitor cannot change another's demo.

## Run it

```bash
cd projects/cluster-control-plane-billing-desk
go test ./...
PORT=8080 go run ./cmd/server      # open http://127.0.0.1:8080
```

## Technical details

- **Stack:** Go 1.22 standard library only (`net/http` method routing, `embed`), one static page, no database; state is in memory and rebuilt on start. Container: multi-stage, non-root, 128 MB, `GET /health`.
- **API (`/api/v1`):** `GET /state`, `POST /clusters` (Idempotency-Key required; 201, 200 on replay, 409, 422), `POST /clusters/{id}/size`, `POST /tick`, `GET /promotions/check?stage=&freight=`, `POST /promotions` (412 when the gate refuses), `POST /promotions/rollback`, `POST /billing/events`, `POST /billing/replay`, `POST /billing/orphan`, `GET /billing/invoice`, `POST /reset`. Bodies are limited to 8 KB; sessions are chosen by `X-Session`.
- **Gate:** prod needs the freight to be current in preprod, soaked at least 2 simulated hours, with an error rate of 1% or less. This models the rule a Kargo-style promotion pipeline enforces; no Kargo or cluster runs here.
- **Billing:** compute at 0.40 per node-hour and storage at 0.0002 per GB-hour (100 GB per node), summed per cluster and metric. The relay stands in for a billing-relay-to-usage-billing-service hop; no external service is called.
- **Tests:** `internal/cp` covers idempotent create, validation, resize rules, the gate, rollback, dedupe, orphan and malformed events, invoice amounts and the running-only billing rule; `cmd/server` covers status codes, replay headers and session isolation.
