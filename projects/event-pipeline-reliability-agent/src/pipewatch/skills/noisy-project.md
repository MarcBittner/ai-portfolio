---
id: noisy-project
title: One project floods the collector
cause: noisy_project
dimension: project_id
action: rate_limit_project
ratio_min: 3.0
explain_min: 0.6
reversible: yes
---
## Symptoms
The collector drops or throttles requests and on-call is paged repeatedly. One project_id out of hundreds supplies most of the throttled requests, for example a misconfigured tracking snippet that fires on every scroll event. Latency for everyone else is unchanged.

## Mitigation
Rate limit the one project at the collector and tell its owner. Do not widen the global limit and do not scale the fleet: the fault is one sender. A rate limit is a mutating action and needs approval.

## Verify
The collector drop rate returns to baseline, the project's traffic is capped at the limit and the page stops firing. Add a per-project quota alert so the next one is a ticket, not a page.
