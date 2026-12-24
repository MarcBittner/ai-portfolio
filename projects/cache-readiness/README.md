# Cache Readiness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cache-readiness-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.24](https://img.shields.io/badge/Go-1.24-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Redis 7.4](https://img.shields.io/badge/Redis-7.4-FF4438?logo=redis&logoColor=white)](https://redis.io/)

Many services keep the data they need fastest in Redis. When Redis runs out of room or loses a
server at a busy moment, the service fails with it. This app checks a Redis cluster before a busy
day or a planned change, and says what would go wrong, how it knows, and how to fix it.

**Live demo: [cache-readiness-demo.tanglement.dev](https://cache-readiness-demo.tanglement.dev)**

The cluster is real and under load. Its business and data are invented.

![The review of a cluster that was made risky](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cache-readiness/docs/screenshot.png)

## Try it

1. Press **Make it risky**. In a few seconds the cluster gets a wrong eviction policy, one oversized customer and a dead replica. The old verdict turns grey.
2. Press **Review the running cluster**. The verdict is **Not ready**, with measured numbers for FO1, MEM3 and SK1.
3. Press **Fix it**. The page waits until old readings are gone, then reviews again by itself.
4. Open **Terraform plan** and pick `replace-kms-key`. It reads like a small security change. The headline says it destroys the replication group.
5. Open **Prove it**, stay on **1. A primary dies** and press **Run this proof**. After about a minute you see how long callers had errors and how many writes were lost after Redis had accepted them.

The **3-minute tour** button walks a similar path.

## Screens

| Screen | What it does |
|---|---|
| Review | One verdict per risk, with evidence, threshold, source and fix |
| Prove it | Five experiments on real Redis servers: a dead primary, a hot shard, full memory, an added shard, a cold cache |
| Live cluster | Slot map, load, latency, memory, nodes and alert rules |
| Terraform plan | Five sample files compared with the cluster that is running |
| Sizing | Shards, replicas and memory, with the arithmetic shown |
| Traces | One lookup and its Redis calls, as OpenTelemetry spans |
| Run on yours | The read-only user and the commands for your own cluster |
| Grafana | A read-only dashboard of the same cluster |

**Use your own files** on the Review screen accepts a snapshot, a Terraform file and a metrics CSV.

## Why it is built this way

- **A missing input does not read as a pass.** A check without its data reads "not checked", and the count stands above the results. Tests cover known gaps; **Try to fool it** lets you look for more.
- **The review can only read.** Its Redis user has a short list of single commands. A test confirms that `SET`, `GET`, `KEYS` and `CONFIG` are refused. The lab's buttons use a separate admin user.
- **A verdict names the source of its limit.** Where no public source exists, the page says the limit is ours. Check ours against your load.
- **The proofs run on real Redis servers.** A primary is killed with SIGKILL, slots move between servers, and keys are evicted. They share one host, so these are not AWS timings.
- **A run on this page greys the old verdict.** The page then offers **Review again**. It does not notice a change made outside the page.

![A proof: what the run showed, and its charts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cache-readiness/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Go server]
  A -->|read-only user| R[(Redis Cluster: 3 primaries, 3 replicas, 1 spare pair)]
  L[Load generator] --> D[Device lookup API] --> R
  D --> S[Stand-in database]
  E[redis_exporter] --> R
  P[Prometheus] --> E
  P --> D
  A --> P
  A -->|starts when opened| G[Grafana] --> P
```

The server, load generator, lookup API and stand-in database are one process.

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.24, one binary for the page and the command line |
| Page | Plain JavaScript with its own SVG charts |
| Redis | `redis-server` 7.4.6 and go-redis v9 |
| Monitoring | Prometheus 3.5, redis_exporter 1.74, Grafana 11.6, OpenTelemetry Go SDK |
| Infrastructure | Terraform module and Kubernetes manifests in [`infra/`](infra/) |

## Run it

Needs Docker.

```bash
docker build -t cache-readiness .
docker run -p 8080:8080 cache-readiness
```

Open `http://localhost:8080`. Set `PORT` to listen on another port.

## Technical details

- **Shared by design:** visitors share one cluster; one each would not fit. One run at a time holds a lock. **Reset sample data** restores the baseline, and a risky state repairs itself after 6 minutes.
- **Privacy:** no sign-in. Uploads are read in memory, 4 MiB at most, and dropped.
- **Memory:** runs under a 256 MB limit, with little to spare in a proof. Grafana starts when opened and pauses during runs.
- **Latency:** the first screen and the scaling proof show the time in Redis apart from the whole lookup. About 2% of lookups wait 20 ms on the stand-in database.
- **Data:** 40,000 invented devices. A restart begins with fresh data.
- **Tests:** each of the 14 rules has cases for its verdicts, real `redis-server` processes run the five proofs, and a browser walks the tour at 1360 and 390 px.
- **Limits:** the lab shows behaviour, not AWS timings. The Terraform module was not applied to AWS. ElastiCache Serverless and Memcached are not supported, and Valkey is not claimed.
- **More:** [design](docs/DESIGN.md), [runbook](docs/RUNBOOK.md), [incident review of a real run](docs/INCIDENT-REVIEW.md), [run it on your own cluster](docs/RUN-ON-YOURS.md).
