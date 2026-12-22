# Runbook

One entry per alert in [`deploy/rules.yml`](../deploy/rules.yml) and in the Kubernetes
[PrometheusRule](../infra/k8s/monitoring/prometheusrule.yaml). The lab's figures are examples, not targets.

## LookupErrorBudgetFastBurn

Page. More than 1.44% of lookups failing over both 5 minutes and 1 hour (14.4 times a 99.9% budget).

1. Split by status. 503 is the API failing against the cache or store. 429 is deliberate shedding: the store is over capacity.
2. Check `redis_up` and connected replicas. A dead primary shows as errors for one shard's share of traffic.
3. A primary just failed over: errors should stop within seconds. If they go on, clients have not refreshed the slot map. Check client timeouts and topology refresh.
4. All shards healthy but the store queue is growing: the cache is cold or evicting. See RedisEvicting.

## LookupErrorBudgetSlowBurn

Ticket. More than 0.6% failing over 30 minutes and 6 hours. Look for a repeating cause: one hot shard, periodic
slow commands (`SLOWLOG GET`), a nightly job filling memory. Run `cachecheck review` and start with SK1, SL1, MEM1.

## RedisDown

Page. The exporter cannot reach a node. If it is a primary, expect a failover: confirm that its replica was
promoted (`CLUSTER SHARDS`). If it is a replica, the shard has no spare (next entry). On ElastiCache, read the
replication group's events; AWS replaces failed nodes.

## RedisReplicaMissing

Page. A primary with data has no connected replica. Losing it now loses its slots until a node is replaced.
Do not reboot the primary: a primary that restarts empty is copied by its replicas
([AWS](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/AutoFailover.html)). Restore the replica, and
check `master_link_status` and the replication backlog so it resyncs without a full copy next time.

## RedisEvicting

Ticket. Memory is at `maxmemory`. First ask what may be lost: under `allkeys-*` any key, under `volatile-*`
only keys with a TTL. If identity records can go, returning devices are being treated as new: change the policy
to `volatile-lru` first, then make room (shards or node size), then separate identity records from short-lived
keys. Find growth with `cachecheck review` (SK2 names the largest hash tag).

## RedisMemoryNoRoomForPeak

Ticket. Under 20% free. Run `cachecheck review --peak N` for the projection per shard and `cachecheck sizing`
for the shape. Reshard before the peak, not during it (proof 4 in the app shows what moving slots costs).

## CacheReviewFailing

Ticket. A scheduled review has a failing check for 15 minutes. Read the report at the service's `/` for the
evidence and the fix. A check that fails right after a planned change is the point: the change did this.

## CacheReviewNotRunning

Ticket. No findings are being scraped. Read the `cachecheck` pod's log. Usual causes: the password changed, the
network policy, or the configuration endpoint's address.
