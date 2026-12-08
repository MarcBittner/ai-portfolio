---
id: ha-duplicates
title: Duplicate series from replicated agents
cause: ha_duplicates
action: enable_dedup
min_twin_share: 0.3
---
## Symptoms
Counters and rates read exactly double. Two Prometheus replicas or two agents write the same targets and differ only in a replica label. Pairs of series have identical labels apart from the replica label and the same values scrape after scrape.

## Mitigation
Enable deduplication with the dedup.minScrapeInterval flag set to the scrape interval, on the storage and query components. Replicas then collapse to one series at query time and during merges. Propose the change and wait for approval; it changes cluster flags.

## Verify
The request rate matches the application's own logs. The count of series per metric halves after merges finish.
