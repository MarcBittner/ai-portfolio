---
id: cardinality-explosion
title: High cardinality from an unbounded label
cause: cardinality_explosion
action: drop_label
min_share: 0.4
min_reduction: 10
min_distinct: 200
max_dead_share: 0.5
---
## Symptoms
Storage memory grows steadily and ingestion slows. One metric dominates the cardinality explorer, and one label on it has hundreds of values: an identifier such as a user, request or session id, so every value creates a new time series. Dropping that label divides the series count of the metric. Most of those series are still alive: new values keep arriving and old ones keep reporting.

## Mitigation
Drop the identifier label at the agent with a labeldrop relabeling rule scoped to that metric, so only the offending metric changes. Check that no dashboard or alert groups by the label first. Propose the change and wait for approval; it changes what is stored.

## Verify
The series count of the metric falls to the product of its remaining labels. Memory stops growing on the next day's graph. Keep a guard: alert when any metric exceeds a series budget.
