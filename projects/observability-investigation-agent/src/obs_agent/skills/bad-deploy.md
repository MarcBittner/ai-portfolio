---
id: bad-deploy
title: Regression after a rollout
cause: bad_deploy
dimension: deploy_sha
action: rollback
ratio_min: 3.0
explain_min: 0.6
---
## Symptoms
Error rate rises on one service right after a rollout. The failing requests carry a single deploy_sha, a canary or partial rollout, while requests on the previous build stay healthy. No other dimension, such as node, region or customer, explains the errors.

## Mitigation
Roll the service back to the previous deploy_sha. Rolling back is a mutating action: propose it, wait for an on-call engineer to approve, and record who approved it. Do not roll forward during the incident.

## Verify
After the rollback, error rate on the service returns to baseline within one window and no request carries the bad deploy_sha. Open a follow-up to bisect the change.
