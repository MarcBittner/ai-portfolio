---
id: backfill-replay
title: Airflow backfill replays events into MongoDB
cause: replay_duplicates
dimension: job
action: pause_dag
ratio_min: 3.0
explain_min: 0.6
reversible: yes
---
## Symptoms
The duplicate rate at the MongoDB sink rises and reports double-count sessions. The duplicated batches come from one job, a backfill DAG that was triggered over a window already loaded, and not from the streaming writers. Delivery is at least once, so a replay without an idempotency key writes each event twice.

## Mitigation
Pause the DAG, then dedupe the replayed window on event id. Pausing is a mutating action and needs approval. Do not delete the sink collection or the source events; the dedupe must be re-runnable.

## Verify
The duplicate rate returns to baseline, row counts for the window match the source count and a rerun of the DAG writes nothing new. Add an idempotency key check to the backfill template.
