# cluster-release-billing-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

**Live:** https://cluster-release-billing-console-demo.tanglement.dev (synthetic customers, no cloud account touched, state kept per browser session)

The control plane of a managed database service, reduced to the three jobs that decide whether customers can trust it: creating and watching their clusters, moving a release from pre-prod to production without breaking them, and billing them for exactly what they used.

![The console after a release promotion, a retry storm and a reconciled invoice](docs/screenshot.png)

## Try it in three minutes

1. **Clusters.** Create `launch-test` on AWS in `eu-west-1`, press *Advance reconcile* twice and watch it go from provisioning to ready. Create one on GCP in an AWS region and the request is refused with the reason. A tenant is capped at four clusters.
2. **Release.** Promote `fr-101` straight to prod: blocked, it never ran in pre-prod. Promote it to pre-prod: its error rate and latency fail the checks, so prod stays closed. Promote `fr-100` to pre-prod, then prod, and every prod cluster moves to it. *Roll back* returns prod to the previous freight.
3. **Billing.** *Send retry storm* delivers 50 usage events five times each: 50 are recorded, 200 are ignored as duplicates. *Deliver to provider* and the invoice reconciles with what the provider holds. Mark the provider down, send another storm, deliver (it fails and the events stay queued), bring it back, deliver again: nothing lost, nothing double counted. *Send late event* dates usage in the already-closed November period; it is billed as an adjustment on the open invoice. An event for another tenant's cluster is rejected.

## Why it is built this way

- **Freight, not versions.** An application version and its configuration revision are promoted together, so a config change cannot reach production on its own.
- **Production only takes what pre-prod proved.** The check result is recorded against the freight; the gate reads the record instead of trusting the caller.
- **Rollback is one step and is logged.** Every state change lands in the audit log with who did it.
- **The ledger key is the event id.** A retry changes nothing. The same id with different numbers is refused, not silently kept, so the ledger stays auditable.
- **A tenant can only bill its own clusters.** Metering events are checked against cluster ownership before they are recorded.
- **Money is integers.** Prices are millionths of a dollar, so totals match the price list exactly.
- **Reconciliation is part of the invoice.** Ledger quantity and provider quantity are compared per metric, and queued events keep the invoice marked as not reconciled.

## Run it

```bash
cd projects/cluster-release-billing-console
go run ./cmd/console          # http://127.0.0.1:8080
go test -race ./...
```

## Technical details

Go standard library only, one static binary, one page of plain JavaScript. No language model is involved: the demo is deterministic.

| Part | Where |
|---|---|
| Cluster create, resize and the reconcile loop | `internal/cp/cluster.go` |
| Freight, stages, checks, promote and rollback | `internal/cp/release.go` |
| Event ledger, relay, provider stand-in, invoice, reconciliation | `internal/cp/meter.go` |
| HTTP API, per-session state | `internal/server/server.go` |

- The ledger lookup and insert happen under one lock; a test sends 200 concurrent copies of one event and expects one record.
- The provider stand-in dedupes on event id like an ingest API with idempotency keys, so a relay retry after an outage is safe.
- Sessions are in memory and capped at 300; the process holds no secrets and calls no outside service.
