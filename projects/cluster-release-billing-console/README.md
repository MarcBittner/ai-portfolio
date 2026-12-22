# cluster-release-billing-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cluster-release-billing-console-demo.tanglement.dev

![console with customer clusters and release stages](docs/screenshot.png)

For the team that runs a managed database service. Customers need three things to go right: their clusters get created, a new release does not break them, and the bill matches what they used. This console does all three. Customers, clusters and usage are invented, and no cloud account is touched.

## Try it
1. Under **Clusters**, keep the name `launch-test` and cloud `aws`, choose region `eu-west-1`, press **Create cluster**, then **Advance reconcile** twice. The new row goes from provisioning to ready.
2. Under **Release promotion**, press **to prod** on `fr-101`: refused, it never ran in pre-prod. Press **to pre-prod** on `fr-101`: its checks fail. Press **to pre-prod** and then **to prod** on `fr-100`: prod moves to it. **Roll back prod** returns it.
3. Under **Usage billing**, press **Send retry storm**: 250 events arrive, 50 are recorded and 200 are counted as duplicates. Press **Deliver to provider**: every row of the reconciliation reads match.
4. Press **Provider down**, **Send retry storm**, **Deliver to provider**. Delivery fails and the events stay queued. Bring the provider back and deliver again: the totals match, with nothing lost or counted twice.
5. Press **Send late event**, then **Deliver to provider**. Usage dated in the closed month shows as a late adjustment on the open invoice.

## Why it is built this way
- An application version and its configuration are promoted together, so a config change cannot reach production on its own.
- Production only accepts a release whose pre-prod checks passed. The gate reads the recorded result and does not trust the caller.
- The usage ledger is keyed on event id. A retry changes nothing, and the same id with different numbers is refused.
- Money is held in whole millionths of a dollar, so totals match the price list exactly.

## Technical details
- Go standard library only, one static binary, one page of plain JavaScript. No language model.
- `internal/cp/cluster.go` creates and reconciles clusters, `release.go` promotes and rolls back, `meter.go` does the ledger, relay, invoice and reconciliation. `internal/server` is the HTTP API.
- The billing provider is a stand-in inside the process that ignores repeated event ids.
- State is kept in memory per browser session.
- Tests: `go test -race ./...` covers retry storms, another tenant's events, provider outage, late events, the pre-prod gate, rollback and session isolation.
- Not included: real cloud provisioning, sign-in, a database.

```sh
docker build -t cluster-release-billing-console . && docker run -p 8080:8080 cluster-release-billing-console
```
