---
id: schema-regression
title: Producer release drops events at the stream processor
cause: bad_release
dimension: producer_version
action: pin_producer
ratio_min: 3.0
explain_min: 0.6
reversible: yes
---
## Symptoms
The drop rate at the stream processor rises right after a producer SDK release. The dropped batches carry a single producer_version, a new schema the processor's validator rejects, while batches from older producer versions pass. The dead-letter topic grows at the same rate. No other dimension, such as region, partition, Druid node or project, explains the drops.

## Mitigation
Pin ingestion to the previous producer schema with a reviewed config change, then replay the dead-letter topic through the idempotent path keyed on event id. Pinning is a mutating action: propose it, wait for an on-call engineer to approve, and record who approved it. Do not delete dead-lettered events.

## Verify
The drop rate returns to baseline within one window, the dead-letter topic stops growing and the replayed events show once in the sink. Open a follow-up to add schema compatibility checks to the SDK release pipeline.
