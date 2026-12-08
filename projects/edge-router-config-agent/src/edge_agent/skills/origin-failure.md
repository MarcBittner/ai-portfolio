---
id: origin-failure
title: Origin pool failing
cause: origin_failure
dimension: upstream
action: failover_origin
ratio_min: 3.0
explain_min: 0.5
---
## Symptoms
A service returns 504 gateway timeouts only on requests proxied to one upstream pool, with durations clustered at the proxy timeout. No rule push changed, and requests to other pools are healthy.

## Mitigation
Mark the pool unhealthy and fail its customers over to the standby pool in the next region, unless a customer's data-residency rule forbids it. Changing pool health is a mutating action and needs approval.

## Verify
Error rate falls once the pool is out of rotation, and the origin owner confirms recovery before the pool is added back.
