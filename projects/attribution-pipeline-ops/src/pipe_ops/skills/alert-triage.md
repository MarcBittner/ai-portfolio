---
id: alert-triage
title: Alert triage and thresholds
cause: false_alarm
dimension:
action:
confirm_ratio_error_rate: 2.5
confirm_ratio_p95: 1.6
slow_factor: 1.5
min_contrast_score: 0.25
explain_min: 0.5
ratio_min: 2.0
min_events: 10
---
## Confirm before you chase
Compare the alerting signal in the incident window with the same stage's baseline. If the ratio is under the confirm threshold the alert is not confirmed: a short blip, a window artifact or a threshold set too tight. Do not page anyone and do not change production.

## Not confirmed, no dimension separates the bad events
When no dimension has a score above the minimum, nothing about the slow or failing batches is different from normal traffic. Close the alert as a false alarm, take no action, and review the alert threshold and window length next working day. Alert noise is a defect: file the threshold change, do not just silence it.
