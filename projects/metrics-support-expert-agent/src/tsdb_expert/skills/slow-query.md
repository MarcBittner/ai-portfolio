---
id: slow-query
title: Slow or timed-out dashboard query
cause: slow_query
action: recording_rule
min_samples: 50000000
---
## Symptoms
A panel over a long range, such as 30 days, times out while shorter ranges work. The selector matches many series: a regular expression on the metric name with a leading wildcard has to be checked against the whole index, and every matched series is read for the full range. The number of samples scanned, not the series count alone, sets the duration.

## Mitigation
Do not raise the query timeout. Precompute the expensive part with a recording rule in vmalert and point the panel at the recorded series, which is short and cheap to read. Use a larger step for long ranges and exact metric names instead of regular expressions. Propose the rule and wait for approval.

## Verify
Rerun the panel over the full range. Samples scanned fall by orders of magnitude and the query returns in well under a second.
