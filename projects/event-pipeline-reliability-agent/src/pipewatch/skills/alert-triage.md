---
id: alert-triage
title: Alert triage, SLO burn and paging rules
cause: false_alarm
dimension:
action:
confirm_ratio_rate: 2.5
confirm_ratio_p95: 1.6
slow_factor: 1.5
min_contrast_score: 0.25
explain_min: 0.5
ratio_min: 2.0
min_events: 10
budget_rate: 0.01
budget_p95: 0.05
page_burn: 8
ticket_burn: 2
blast_max: 0.5
---
## Confirm before you chase
Compare the alerting signal in the incident window with the same stage's baseline. If the ratio is under the confirm threshold the alert is not confirmed: a short blip, a window artifact or a threshold set too tight. Do not page anyone and do not change production.

## Page only on a fast burn
Page on-call when the error budget burns at 8 times the sustainable rate or faster. Between 2 and 8 times, open a ticket and do not page. Under 2 times, record it and move on. A page must name the stage and the one dimension value behind it, so the person paged can act.

## Not confirmed, no dimension separates the bad events
When no dimension has a score above the minimum, nothing about the slow, dropped or duplicated batches is different from normal traffic. Close the alert as a false alarm, take no action, and review the alert threshold and window length next working day.
