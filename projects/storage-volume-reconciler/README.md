# storage-volume-reconciler

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

GPU training jobs need fast shared storage, and someone has to turn "this job needs 512 GiB of checkpoint space and 1.5 TB of dataset" into exports, quotas and bandwidth limits on the storage system, then notice when it drifts or slows down. This demo does that from a manifest. You declare the volumes, a control loop makes two simulated storage systems match, and telemetry tells you why a volume is slow and which manifest edit fixes it.

**Live:** https://storage-volume-reconciler-demo.tanglement.ai (simulated backends, no sign-in)

## Try it in three minutes

1. Press **Reconcile**. The backends are empty, so the plan is five creates: two checkpoint volumes and a scratch volume on the all-flash backend, two datasets on the scale-out NAS.
2. Press **Delete export of dataset-text**, read the plan (one `repair-export`), reconcile. Then **Shrink quota of ckpt-train-a** (one `expand`) and **Leave an orphan volume**. The orphan is reported but only deleted with **Reconcile and prune orphans**.
3. Open **Telemetry and diagnosis**. The two checkpoint writers burst together and push the flash backend past 85% bandwidth, so every volume on it sees tail latency many times its baseline. The diagnosis names both writers and proposes a QoS cap. **Apply the fix to the manifest**, then **Reconcile**: the cap goes to the backend and the finding disappears.
4. Press **Fill dataset-text**. A `quota-near-full` finding appears with a grow patch. Apply it and reconcile.
5. Edit the manifest yourself: put a QoS cap on a claim in the NAS class and the plan rejects it, because that backend has no per-volume QoS. Shrink a claim and the plan refuses, because quotas only grow.

## Why it is built this way

- **One narrow driver interface** (`Driver` in `internal/vrec/driver.go`): create, expand, set export, set QoS, delete, list. Every call is idempotent. A real backend (a scale-out NAS, an all-flash NFS system, or a CSI controller calling either) implements the same eleven methods.
- **The plan is a pure diff** of desired against what the drivers report. It never trusts its own last write, so drift made behind its back is found the same way a first run is.
- **Backends refuse what real ones refuse:** reserved capacity (the NAS does not overcommit, the flash backend does 2x), QoS only where the profile has it, quotas that only grow, a create that repeats with a different size.
- **Orphans are never deleted by default.** The loop reports them and removes them only when told to prune.
- **Diagnosis ends in a manifest edit,** not a console tweak, so the fix is reviewable and survives the next reconcile.

## Technical details

- Go 1.22, standard library only, one static binary in a distroless non-root image.
- Run: `go run ./cmd/vrec`, then open http://localhost:8080. Gate: `go test ./...` and `go run ./cmd/vrec eval`, which drives the whole scenario (empty to converged, three drifts healed, saturation diagnosed and cleared by its own patch, quota grown) and exits 1 on any miss.
- API: `GET /api/state`, `PUT /api/desired`, `GET /api/plan`, `POST /api/apply[?prune=1]`, `POST /api/drift`, `POST /api/patch`, `GET /api/telemetry`, `GET /api/diagnose`, `GET /metrics` (Prometheus text: pending actions, backend p95 use, per-volume p99 latency and used percent), `GET /health`.
- Telemetry is synthetic and deterministic: checkpoint writers burst for three ticks in eight, datasets read steadily, latency grows as `base / (1 - utilisation)` capped at 97% so it stays finite. Saturation is p95 bandwidth use of 85% or more; a quota finding is 90% used.
- Limits: the backends are in-memory simulators with the two profiles above, not a PowerScale or VAST API client, and there is no Kubernetes or CSI gRPC server in the loop. State resets on restart.

| Path | What it holds |
|---|---|
| `internal/vrec/driver.go` | driver interface and the simulated backends |
| `internal/vrec/cluster.go` | manifest, validation, plan, apply, drift |
| `internal/vrec/telemetry.go` | load model, saturation and quota diagnosis |
| `internal/vrec/eval.go` | the end-to-end scenario used by `eval` and the tests |
| `cmd/vrec/web/index.html` | the page |
