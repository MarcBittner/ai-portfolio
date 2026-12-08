---
id: series-limit
title: Hourly new-series limit reached
cause: series_limit
action: raise_limit
min_usage: 0.9
max_share: 0.4
---
## Symptoms
New services never appear and the counter of rows dropped by the series limit keeps rising. The number of series active in the last hour is at or near the configured hourly limit. No single metric or label dominates: growth is spread over many metrics, so this is capacity, not a cardinality bug.

## Mitigation
Raise the maxHourlySeries limit with headroom and size memory for it. Add an alert at eighty percent of the limit. Propose the change and wait for approval; it changes cluster flags and memory needs.

## Verify
Dropped rows stop increasing and the new services show up. Usage of the limit sits below eighty percent.
