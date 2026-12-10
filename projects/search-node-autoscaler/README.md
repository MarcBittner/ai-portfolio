# search-node-autoscaler

A search cluster that runs self-hosted, in a cloud, or both has to grow when queries pile up and shrink when they stop, without anyone watching. This demo is that control loop for a Lucene-style search cluster, written in Go: every minute it reads query load and p95 latency on the data nodes and adds nodes, drains one, holds, or says it cannot act. Every decision carries the rule that fired and the numbers behind it.

**Live:** https://search-node-autoscaler.demo.tanglement.ai (simulated cluster; nothing touches a real one)

## Try it in three minutes

1. The page opens on **Flash spike**: load jumps from 600 to 2400 queries per second at minute 20. The controller adds 6 nodes in one step. Latency stays high for two minutes while the new nodes restore their shards from the object-store snapshot, then drops back under target.
2. In the decision table, press **Explain** on minute 20. A small model rewrites the controller's reason for a teammate. If it states a number the controller did not compute, its text is replaced by a fixed template and the page says so.
3. Watch the scale-downs after the spike: one node at a time, five minutes apart, each only after latency has stayed low and the busiest recent minute would still fit on one node fewer.
4. Pick **Night lull**. The cluster shrinks to 3 nodes, not the policy minimum of 2: 360 GB of shards only fit under the 85% disk watermark on 3 nodes.
5. Pick **Disconnected site**: fixed hardware, 4 nodes. Load climbs past what 4 nodes can serve and the controller reports **blocked** with what would fix it instead of pretending.
6. Change the target, the cooldowns or the cap and run again; the custom resource at the bottom changes with it. Press **Review this run** for a short review of latency against cost.
7. Press **Run the cases** to compare the controller with answers worked out by hand.

## Why it is built this way

- The control loop decides; the model only phrases what the loop already decided, and the demo works with no model at all.
- Scale up in one step to the size the load needs, scale down one node at a time: adding too little during a spike costs users, removing too much costs a shard relocation storm.
- New nodes count as capacity on the way, so the controller does not keep adding while they warm up.
- Safety floors come from the data, not only the policy: each copy of a shard on its own node, and all shards under the disk watermark.
- The cost of autoscaling is shown against running the peak size all the time, because that is the trade a team is actually making.

## Technical details

Go, standard library only; one static binary in a distroless image.

- `internal/scale`: latency model (p95 = base / (1 - utilisation), saturating at 95%), node count needed for a target, floors (policy minimum, replicas + 1, disk watermark), warm-up time from shard size and snapshot recovery rate, and the per-minute reconcile loop with scale-up cooldown, scale-down cooldown and a calm window. `Resource` renders the policy as a `SearchCluster` custom resource.
- `internal/llm`: client for the shared model gateway (`LLM_GATEWAY_URL`) that rejects replies stating numbers absent from the facts, with a labelled template fallback.
- API: `GET /api/scenarios`, `POST /api/run`, `POST /api/explain`, `POST /api/summary`, `GET /api/eval`, `GET /health`.

Limits: one index and one node type; load is a fixed trace, not a live metric feed; shard placement within nodes and query fan-out per shard are not modelled.

```bash
go test ./...
go run . eval
go run .          # http://127.0.0.1:8080
```
