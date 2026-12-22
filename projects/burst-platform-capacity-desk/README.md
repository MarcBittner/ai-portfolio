# burst-platform-capacity-desk

A payments platform runs on Kubernetes (EKS), Redis, CockroachDB, Kafka and Temporal. When traffic jumps several times over in minutes, one layer breaks first and the rest queue behind it. This desk shows which one, what to change, how a product team gets new infrastructure from a short spec without writing it twice, and how to get the delivery pipeline under 10 minutes.

**Live:** https://burst-platform-capacity-desk-demo.tanglement.dev. Synthetic platform, fictional numbers; everything is computed by code, no model is involved.

## Try this (about 3 minutes)

1. **Burst traffic.** Pick *payday* (4x) and press *Run the burst*. At 3,600 requests per second the CockroachDB ledger saturates, because 46% of writes hit one range (a sequential key), Kafka is nearly full because 8 consumers serve 12 partitions, and EKS and Temporal are at 80%. The plan changes the key to a hash-sharded index, raises partitions and consumers together, adds nodes and workers, and the table is recomputed with every layer under the saturation line.
2. Pick *outage-retry-storm* (14x). Scaling limits are reached and the desk says so, and recommends load shedding and retry budgets at the edge instead of pretending more nodes fix it.
3. **One spec, two languages.** Press *Render and check*: six lines of spec become a Terraform module call and the same call as a Pulumi component, plus the list of pieces the platform owns (deployment, IAM role, monitors, database, topic, cache). Change the owner to `ops` or consumers to 20 and the policy checks refuse it.
4. **CI/CD.** Press *Optimise the pipeline*: the critical path goes from over 30 minutes to under 10 by caching dependency and image layers and sharding unit and integration tests so no shard runs more than the target.

## Why it is built this way

- Utilisation per layer is arrival over capacity, with p99 growing as 1/(1 - utilisation). It is simple on purpose: the point is to find the binding constraint, not to simulate a cluster.
- A single hot key caps a distributed database at one node's throughput; a consumer group caps a topic at min(partitions, consumers); a cache under memory pressure evicts and pushes reads to the database. Each is modelled as its own rule.
- Product teams own a spec, the platform owns the modules behind it, so Terraform and Pulumi stay abstractions and policy is checked before anything is applied.
- The pipeline is a dependency graph; only stages on the critical path matter, and shards are sized from a time target.

## Technical details

FastAPI with a static page, no database. `capacity.py` (burst model and plan), `iac.py` (spec, policy, renderers), `ci.py` (critical path, sharding). Endpoints: `GET /health`, `GET /api/burst?scenario=`, `POST /api/spec`, `GET /api/ci?shard_target=`. Tests in `tests/`.
