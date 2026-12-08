---
id: provider-degradation
title: Delivery provider degraded
cause: provider_degradation
dimension: provider
action: failover_provider
ratio_min: 3.0
explain_min: 0.5
---
## Symptoms
One channel returns 504s and timeouts only for deliveries sent through one provider, with durations clustered at the client timeout. No deploy changed, and deliveries through the other provider on the same channel are healthy. This is an upstream outage or throttle, not our workers.

## Mitigation
Fail the channel over to the secondary provider: shift the routing weight for the degraded provider to zero, keep retries on the secondary with backoff, and watch its rate limits. Changing provider routing is a mutating action and needs approval. Post the provider status page link to the incident channel.

## Verify
Failure rate falls once routing moves, the secondary stays under its rate limit, and the provider confirms recovery before traffic is shifted back gradually.
