---
id: bad-deploy
title: Failing batches after a release
cause: bad_deploy
dimension: build
action: rollback
ratio_min: 3.0
explain_min: 0.6
---
## Symptoms
The failed-batch rate rises on one stage right after a release. The failing batches carry a single build, a canary or partial rollout, while batches on the previous build stay healthy. No other dimension, such as node pool, region or source, explains the failures.

## Mitigation
Roll the stage's workers back to the previous build. Rolling back changes production: propose it, wait for an on-call engineer to approve, and record who approved it. Do not roll forward during the incident. Draft the manifest change as a pull request so the rollback is in version control.

## Verify
After the rollback, the failed-batch rate returns to baseline within one window and no batch carries the bad build. Open a follow-up to bisect the release.
