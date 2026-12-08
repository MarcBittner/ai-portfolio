---
id: pod-churn
title: Series churn after rolling updates
cause: pod_churn
action: stream_aggregate
min_dead_share: 0.7
min_born_ratio: 0.5
min_reduction: 10
---
## Symptoms
Active series look normal but the index is large, ingestion spikes after every rollout, and queries over long ranges slow down. Each deploy gives every pod a new name, so the old series stop and brand new ones start: a high churn rate. Most series seen over the last day are no longer alive.

## Mitigation
Aggregate the per-pod metric before storage with stream aggregation, removing the pod label, so the stored series stays the same across rollouts. Keep per-pod series only for the few metrics an alert needs. Propose the change and wait for approval.

## Verify
The number of new series per hour drops to near zero outside real scaling events. Index size stops growing with each deploy.
