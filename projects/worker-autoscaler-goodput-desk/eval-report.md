# Eval report

Offline, deterministic: `python -m goodput.evaluate`.

```
gate     must_block  9/9
gate     must_allow  6/6
replies  usable      2/2
replies  unusable    6/6
planner  agent-burst    slo 0/3->3/3 goodput 89.8->47.9% cost 2.786->5.407 wasted 0->307s ok
planner  spot-reclaim   slo 0/2->2/2 goodput 74.9->80.5% cost 1.987->2.487 wasted 5056->300s ok
planner  gpu-inference  slo 2/3->3/3 goodput 79.2->54.3% cost 11.115->13.567 wasted 0->10s ok
planner  quota-wall     slo 0/2->1/2 goodput 87.0->79.2% cost 4.307->3.557 wasted 0->0s ok
PASS
```
