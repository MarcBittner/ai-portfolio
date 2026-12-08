---
id: cache-eviction
title: Cache memory full and evicting
cause: cache_eviction
dimension: host
action: resize_cache_node
---
## Symptoms
Cache hit rate falls while memory use sits at its limit and the evicted keys per second jump from near zero. The database behind the cache gets busier because every miss is a read. Often follows a release that caches larger values.

## Mitigation
Raise the cache node size one step through the Terraform module, plan first, apply on approval. This is a mutating action: propose it and wait for a DBRE to approve it. Do not flush the cache; that makes the miss storm worse.

## Verify
Evictions return to near zero, hit rate recovers within minutes and database load drops. Review key sizes and TTLs with the owning team.
