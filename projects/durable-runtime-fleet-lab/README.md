# durable-runtime-fleet-lab

![fleet after a pod kill: all six onboardings complete, no duplicates](docs/screenshot.png)

A small fleet of workers onboards six customers into their own cloud accounts, one step at a time: assume a role, create a network endpoint, create a namespace, provision a load balancer, deploy the runtime, run a smoke test. You kill a worker at the worst possible moment, right after the cloud call succeeded and before the progress record was written, and watch what happens.

**Live:** https://durable-runtime-fleet-lab.demo.tanglement.ai (simulated cloud, synthetic tenants).

## Try this (about 3 minutes)

1. Leave **Durable** selected and press **Start with scripted pod kill**. pod-2 dies mid-step. A control loop notices, starts pod-2b, and the unfinished workflows resume from the journal. All 6 finish, with 0 duplicate resources, 1 repeated cloud call answered from its idempotency key, and 0% of the error budget used.
2. Switch to **Naive retry** (no journal, no keys) and press the same button. The restarted workflow creates a second endpoint, then fails on the namespace that already exists. 5 of 6 finish, 4 resources leak (with a monthly cost), and the error budget burns at 3.33x.
3. Press **Start without a fault**, then **Kill a pod** yourself while it runs. When the run ends, press **Explain this incident**, then triage the four sample alerts at the bottom.

The copilot is labelled with who answered. A small CPU model on the shared gateway writes the summary and picks a runbook action; code checks every number in the summary against the computed facts and accepts a runbook choice only if it names exactly one known action. A rejected or failed answer falls back to rule-written text and says so. On the fourth sample alert the small model usually picks the wrong action, and the page shows that it disagrees with the rule baseline.

## Why it is built this way

A durable workflow is a platform feature, not application code: the platform owns the journal, the retry and the recovery, so a pod loss is a non-event for the customer. The demo makes the dangerous window visible. Write the intent, call the cloud with an idempotency key derived from workflow and step, then record the result. A crash anywhere in that sequence replays safely. The same fleet without those two pieces leaks money and fails the customer. Reliability is shown the way an on-call engineer reads it: SLI, error budget, burn rate and time to recover.

Pods are goroutines and the customer cloud is a simulation, so no real Kubernetes or cloud account is touched. The journal, idempotency, replay, reconciler and SLO calculations are the real logic and are covered by tests.

## Run locally

```bash
cd projects/durable-runtime-fleet-lab
go test -race ./...
go run ./cmd/fleetlab eval        # exits 1 if durability or the triage baseline regress
PORT=8080 LLM_GATEWAY_URL=... go run ./cmd/fleetlab
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** Go 1.22, standard library only, one static binary (distroless image, about 128 MB limit), embedded single-page UI that polls the run snapshot.
- **Engine (`internal/engine`):** per-workflow journal with `intent` and `result` entries keyed `workflow/step`. Replay skips steps that have a result. A step with an intent but no result is re-executed with the same idempotency key. A reconciler detects a dead pod after a heartbeat delay and starts a replacement that adopts its unfinished workflows. Faults fire at the after-effect, before-commit point.
- **Cloud simulation (`internal/cloud`):** keyed calls return the first result; unkeyed create calls duplicate; the namespace call rejects a second create with `AlreadyExists`.
- **SLO:** SLI is the share of onboardings that complete within 3 s, target 95%, burn rate is the bad fraction divided by the allowed fraction, MTTR runs from the kill to the last adopted workflow finishing. `GET /metrics` exposes run totals in Prometheus text format.
- **Copilot (`internal/copilot`):** shared LLM gateway client, facts contain counts only so the guided requests are identical and cache on the gateway. Summary uses at most 60 tokens (small CPU lane).
- **API:** `GET /health`, `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/kill`, `POST /api/runs/{id}/explain`, `POST /api/triage`, `GET /api/info`, `GET /metrics`. Up to 4 fleets run at once; the last 30 are kept in memory.
- **Not claimed:** no Rust, no Kubernetes operator and no real storage layer. Real durable runtimes persist the journal in a log-structured store; here it is in memory and rebuilt on start.
