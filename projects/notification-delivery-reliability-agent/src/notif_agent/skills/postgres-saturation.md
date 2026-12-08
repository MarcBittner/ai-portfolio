---
id: postgres-saturation
title: Postgres shard saturation
cause: db_saturation
dimension: pg_shard
action: rebalance_shard
ratio_min: 2.5
explain_min: 0.5
connections_percent: 85
replication_lag_seconds: 5
---
## Symptoms
Time to hand off to the provider climbs only for deliveries whose tenant lives on one pg_shard, while the same workers serving other shards are fine. Aurora Postgres signs: connections above 85 percent of the pool, replication lag above 5 seconds, a long lock wait in pg_stat_activity, or a hot tenant's preference lookups sequentially scanning.

## Mitigation
Move the heaviest tenants off the shard and add a read replica for preference reads; raise the pooler limit only as a stopgap. Moving tenants is a mutating action and needs approval. Check for a missing index on the preference lookup before adding capacity.

## Verify
p95 returns to baseline, connections on the shard fall under the limit, and no slow delivery carries the saturated pg_shard.
