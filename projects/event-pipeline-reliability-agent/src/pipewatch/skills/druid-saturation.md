---
id: druid-saturation
title: Druid ingestion saturation on one middle manager
cause: ingest_saturation
dimension: druid_node
action: rebalance_tasks
ratio_min: 2.5
explain_min: 0.5
reversible: yes
---
## Symptoms
Dashboards go stale: the time from Kafka to a queryable segment grows on one druid_node (a middle manager) while the others keep up. Task slots on that node are full, segment handoff queues and heap or disk is saturated. Kafka itself is healthy.

## Mitigation
Drain the node so no new tasks are assigned to it, raise the supervisor's task count and let the remaining nodes pick up the partitions. Draining is a mutating action and needs approval. Do not restart the supervisor during the incident: it drops in-flight segments and extends the gap.

## Verify
Time to a queryable segment returns under the freshness objective, handoff queues are empty and the drained node can be returned to service after a capacity review.
