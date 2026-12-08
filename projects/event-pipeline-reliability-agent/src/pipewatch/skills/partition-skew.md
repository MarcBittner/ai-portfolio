---
id: partition-skew
title: Hot Kafka partition and consumer lag
cause: partition_skew
dimension: partition
action: scale_consumers
ratio_min: 2.5
explain_min: 0.5
reversible: yes
---
## Symptoms
Events are late but not lost: lag concentrates on one partition of the events topic while the other partitions drain normally. Consumer lag on that partition is above the freshness objective, usually a hot key or one slow consumer holding the partition.

## Mitigation
Add consumers and rebalance the partition, then find the hot key and split it. Scaling consumers is a mutating action and needs approval. Do not reset offsets or purge the topic: the events are real visitor behaviour and the reports built on them need every one.

## Verify
Lag on the partition returns under the freshness objective, p95 returns to baseline and the oldest unconsumed event age falls with it.
