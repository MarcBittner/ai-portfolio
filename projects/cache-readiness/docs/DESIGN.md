# Design: the device identity cache

The subsystem behind "have we seen this device before?". A generic sample, sized by the lab's measurements.

## Requirements

- Answer a lookup while someone is logging in or paying: tight latency, 99.9% availability.
- Never treat a known device as new because the cache forgot it.
- Survive the loss of a node without paging anyone to repair it, and of a zone without losing data held in other zones.
- Grow by adding capacity while serving.
- Keep counters and visit history, which may be lost and rebuilt.

## Data

| Data | Lifetime | If lost |
|---|---|---|
| Identity record `id:{fp}` | no TTL | a returning device looks new: wrong decisions downstream |
| Visit history `vh:{fp}` | 24 h | weaker signal, rebuilds |
| Velocity counter `vel:{fp}` | 10 min | under-counts for one window |

All three share the hash tag `{fp}`, so one device is one slot and one pipeline. The tag is the device, never the
customer: a customer tag puts all their traffic on one shard (proof 2 measured 2.1 to 2.6 times the average).

## Options

| Option | For | Against |
|---|---|---|
| A. One cluster, `allkeys-lru` | simple, never refuses a write | forgets identity records: 10% of returning devices wrongly new in proof 3 |
| B. One cluster, `volatile-lru` | identity records are never evicted | works only while they fit; then writes fail for everything |
| C. Two clusters: identity with `noeviction`, short-lived data with eviction | each limit is visible and sized on its own | two things to run and pay for |
| D. Identity in the database, cache in front | durable | the database takes every miss; a cold cache floods it (proof 5) |

## Decision

C, with the database as the record of truth behind the identity cluster. `noeviction` turns "we are forgetting
devices" into "writes are failing", which alerts. A memory alarm at 70% gives time to add shards. Until the
split exists, B is the safe setting and MEM3 checks it.

Cluster mode, at least one replica per shard in another zone, automatic failover (which cluster mode requires),
reserved memory left at 25%, encryption in transit and at rest, one ACL user per application and a read-only one
for review. The Terraform module in [`infra/terraform`](../infra/terraform) encodes this.

## Client behaviour

Dial and read timeouts of a few hundred milliseconds, a budget per request, a slot map refresh on error, bounded
retries. On a cache error read the store, behind a concurrency limit, and skip the writes. Join concurrent misses
for one device.

## Failure cases

| Failure | What happens | Measured in the lab |
|---|---|---|
| Primary dies | replica elected; that shard errors meanwhile | 3.2 to 4.7 s to a new primary (suspected after 2.4 to 2.9 s), ten valid kills on one host at `cluster-node-timeout` 2 s, 2026-12-22 |
| Writes in flight at failure | acknowledged writes lost | 227 to 235 of 1,344 to 1,531 with a 250 ms link fault (five kills); 0 of those confirmed by `WAIT` |
| Planned failover | replica takes over | 19 to 57 ms, no caller errors |
| Cache cold | every lookup hits the store | unprotected: p99 over 1 s; protected: excess refused at once |
| Reshard | `ASK` and `MOVED` while slots move | 0 to 24 failed lookups in a phase of 9,000 to 18,000 |
| Zone lost | primaries there fail over together | not run: one host. `cachecheck sizing` shows the arithmetic |

ElastiCache timings differ; measure them with `test-failover`.

## Rollout

1. Run `cachecheck review` on the current cluster and keep the report.
2. Create the new cluster from the module; review the plan with `--plan`.
3. Write to both, read from the old. Compare answers.
4. Backfill identity records from the database at a pace the database can bear.
5. Read from the new for 1%, then 10%, then all. Keep the old writable until a full peak has passed.
6. Roll back by moving reads; no data migration is needed to go back while dual writing.

## What to watch

Error budget burn, p99 from the client, evictions on the identity cluster (must be zero), memory against
`maxmemory`, commands per shard (max over mean), replica links and lag, store queue depth, and the scheduled
review's findings.
