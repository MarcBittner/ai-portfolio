---
id: alert-triage
title: Alert triage and thresholds
cause: false_alarm
action:
confirm_ratio_p95_ms: 1.6
confirm_ratio_conns_pct: 1.4
confirm_ratio_repl_lag_s: 3.0
confirm_ratio_hit_rate: 1.1
explain_min: 0.5
rate_ratio_min: 5.0
gain_min: 10.0
conns_share_min: 0.5
conns_ratio_min: 3.0
conns_pct_min: 85.0
mem_pct_min: 98.0
evictions_ratio_min: 50.0
write_ratio_min: 3.0
---
## Confirm before you chase
Compare the alerting metric in the incident window with the same host's baseline. If the ratio is under the confirm threshold the alert is not confirmed: a short blip, a scheduled maintenance window or a threshold set too tight. Do not page anyone and do not change production.

## Not confirmed, nothing else moved
When the alert is not confirmed and the events list shows a scheduled window such as a snapshot or backup, close the alert as a false alarm, take no action, and review the alert threshold and window length next working day.
