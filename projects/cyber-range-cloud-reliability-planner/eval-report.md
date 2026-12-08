# Eval report (offline, deterministic)

6 seeded range incidents plus generated variants (other seed, onset, cloud, magnitude, a coincidental image release) and weak-evidence cases that must escalate. Regenerate: `./run.sh eval`. The generators were written alongside the agent, so this is a regression guard, not a benchmark.

```
class                  n  correct  accuracy
bad_image             13       13       1.0
quota_exhausted       13       13       1.0
provider_outage       13       13       1.0
noisy_alert           13       13       1.0
config_drift          13       13       1.0
false_alarm           13       13       1.0
escalate               6        6       1.0
{"accuracy": 1.0, "evidence": 1.0, "no_action": 1.0, "retrieval": 1.0, "escalate": 1.0} gate {"accuracy": 0.95, "evidence": 1.0, "no_action": 1.0, "retrieval": 0.9, "escalate": 0.95}
PASS []
```
