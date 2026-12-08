---
id: config-drift
title: Configuration drift
cause: config_drift
dimension: config_version
action: revert_config
ratio_min: 2.5
explain_min: 0.5
---
## Symptoms
Latency rises only on pods that run a particular config_version although every pod runs the same build and deploy_sha. A config push reached part of the fleet, for example a cache setting.

## Mitigation
Revert the configuration to the last known good config_version and redeploy the config. Reverting is a mutating action and needs approval.

## Verify
All pods report the same config_version and p95 returns to baseline.
