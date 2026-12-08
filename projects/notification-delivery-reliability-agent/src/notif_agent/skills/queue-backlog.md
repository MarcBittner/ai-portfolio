---
id: queue-backlog
title: Queue partition backlog
cause: queue_backlog
dimension: queue_partition
action: scale_consumers
ratio_min: 2.5
explain_min: 0.5
consumer_lag_seconds: 60
---
## Symptoms
Deliveries are late but not failing: latency concentrates on one queue_partition of the SQS or Kafka topic while the other partitions drain normally. Consumer lag on that partition is above 60 seconds, usually a hot key or one slow consumer holding the partition.

## Mitigation
Add consumers and rebalance the partition, then find the hot key and split it. Scaling consumers is a mutating action and needs approval. Do not purge the queue: the messages are real notifications.

## Verify
Lag on the partition returns under the threshold, p95 returns to baseline, and the oldest message age falls with it.
