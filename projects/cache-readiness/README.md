# cache-readiness

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cache-readiness-demo.tanglement.dev

![review of a risky cluster](docs/screenshot.png)

A team that depends on Redis or ElastiCache wants to know one thing before a traffic peak or a change: is this cluster ready? `cachecheck` joins what the Terraform plan declares, what the cluster really is and what the metrics show, and gives one verdict per risk with the evidence, the threshold and the fix. It only reads. The live page runs it against a real six node Redis Cluster under load, which you can break and repair. The business and the data are invented.

## Try it

1. Press **Review the running cluster**. The verdict is **Ready**, and the list above it says what was not checked.
2. Press **Make it risky**: a wrong eviction policy, a big customer under one hash tag, a replica killed.
3. Review again. **Not ready**, with measured numbers for FO1, MEM3 and SK1. Open MEM3 and press **Prove it on the lab cluster**.
4. Press **Fix it** and review again.
5. Open **Terraform plan** and pick `replace-kms-key`: a small security change that destroys the cluster.

The **3-minute tour** walks the same path.

## Why it is built this way

- A check that lacks its input reads **not checked**, never pass, and those are listed first.
- Every threshold shows its source. Where there is none, it says **ours** and can be edited.
- The review user has single read commands and no `@read` category, so it cannot read values.
- The collector walks the whole keyspace and samples every n-th key. Redis 7.4 `SCAN` goes slot by slot in cluster mode, so stopping early would only see the low slots.
- Each proof uses real processes: a primary is killed with SIGKILL, slots really move, keys are really evicted.
- One lab, one lock: everyone watches the same run, and the cluster is checked healthy before the next may start.

## Technical details

- Go 1.24, go-redis v9, one binary: `cachecheck collect | review | sizing | serve | serve-lab`. Web page in plain JavaScript with its own SVG charts.
- One container: 8 `redis-server` 7.4.6 processes (3 primaries, 3 replicas, a spare pair), Prometheus 3.5, redis_exporter 1.74, Grafana 11.6 read only, OpenTelemetry Go SDK traces. No persistence; data resets on restart.
- Terraform module, plan files written by Terraform and Kubernetes manifests in [`infra/`](infra/). Never applied to AWS.
- Docs: [design](docs/DESIGN.md), [runbook](docs/RUNBOOK.md), [incident review of a real run](docs/INCIDENT-REVIEW.md), [run it on your own cluster](docs/RUN-ON-YOURS.md).
- Tests: every rule pass, fail and not checked; integration tests on real `redis-server` with the race detector, including all five proofs; `promtool` rule tests; a browser walk of the tour at 1360 and 390 px; the Terraform and manifest checks.
- Limits: six processes on one host, so it shows behaviour, not AWS timings. Cluster mode and primary-replica Redis OSS only. No ElastiCache Serverless, no Memcached, no AWS API calls. Valkey is not claimed.

```sh
docker build -t cache-readiness . && docker run -p 8080:8080 cache-readiness
```
