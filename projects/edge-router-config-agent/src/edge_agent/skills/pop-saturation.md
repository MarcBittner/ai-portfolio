---
id: pop-saturation
title: One edge POP saturated
cause: pop_saturation
dimension: pop
action: drain_pop
ratio_min: 2.5
explain_min: 0.5
pop_cpu_percent: 85
---
## Symptoms
p95 latency climbs for requests served by one POP while the same service at other POPs is fine. Slow requests concentrate on one pop across several services, with the occasional 503 under load. Thresholds: POP cpu above 85 percent or connection queue growing for five minutes.

## Mitigation
Drain the POP: withdraw its anycast announcement or lower its DNS weight so the nearest healthy POPs take the traffic. Check first that the remaining POPs have headroom for the moved load; the replay does this. Draining is a mutating action and needs approval.

## Verify
p95 for the service returns to baseline and no slow request carries the drained pop. Re-announce the POP only after capacity is added.
