---
id: pool-saturation
title: Node pool saturated by a traffic spike
cause: saturation
dimension: node_pool
action: scale_pool
ratio_min: 2.5
explain_min: 0.5
---
## Symptoms
Batch lag climbs on one stage and the slow batches sit on a single node pool, often a spot pool, while the other pools stay near baseline. Failures are timeouts, not errors from a bad build. A campaign or flash sale usually started earlier than planned.

## Mitigation
Raise the autoscaling ceiling on the saturated pool and scale consumers on lag rather than CPU, so the next spike scales itself. Capacity changes are proposed with the evidence and wait for approval. Check cost per minute afterwards: more replicas on a spot pool are cheap, on-demand ones are not.

## Verify
Lag on the stage returns to baseline within two windows and no pool is pinned at its replica ceiling. Add the pool's ceiling to the capacity plan.
