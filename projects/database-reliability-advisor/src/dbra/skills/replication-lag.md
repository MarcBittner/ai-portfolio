---
id: replication-lag
title: Replica lag during a bulk write job
cause: replication_lag_batch
dimension: job
action: throttle_job
---
## Symptoms
Replica lag grows steadily while the primary's write throughput is several times its baseline. A batch job such as a backfill started a few minutes before the lag began. The replica applies changes more slowly than the job produces them.

## Mitigation
Throttle the job to a fraction of its write rate so the replica can catch up; do not fail over to a lagging replica. Throttling is a mutating action: propose it, wait for approval, and record who approved it. Large backfills should run in small batches with a pause on lag.

## Verify
Lag falls back under the alert threshold and the job's write rate is steady and bounded. Add a lag check to the job's batch loop.
