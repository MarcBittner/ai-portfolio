---
id: bad-deploy
title: Regression after a worker rollout
cause: bad_deploy
dimension: build_sha
action: rollback
ratio_min: 3.0
explain_min: 0.6
---
## Symptoms
The failure rate of one channel rises right after a rollout. The failing deliveries carry a single build_sha, a canary or a partial rollout, while deliveries handled by workers on the previous build stay healthy. No other dimension, such as region, Postgres shard or tenant, explains the failures.

## Mitigation
Roll the channel's workers back to the previous build_sha with a health-checked rollout. Rolling back is a mutating action: propose it, wait for an on-call engineer to approve, and record who approved it. Do not roll forward during the incident.

## Verify
After the rollback the failure rate returns to baseline within one window and no delivery carries the bad build_sha. Open a follow-up to bisect the change and add a canary gate on delivery success.
