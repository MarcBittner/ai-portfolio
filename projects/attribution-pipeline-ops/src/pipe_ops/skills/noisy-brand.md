---
id: noisy-brand
title: One brand drives the alert
cause: noisy_tenant
dimension: brand
action: isolate_brand
ratio_min: 2.0
explain_min: 0.5
---
## Symptoms
Ingest rejections keep paging, and most of the rejected batches belong to a single brand hitting its quota, while all other brands are healthy. The rejected batches return in a few milliseconds.

## Mitigation
Move the brand to its own consumer group with a rate quota so its burst no longer competes with other brands. This changes production: propose it, wait for approval and audit the decision. Do not widen the global limit.

## Verify
The rejection rate for everyone else returns to baseline and the brand's rejects are counted under its own alert.
