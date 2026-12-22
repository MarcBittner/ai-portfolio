# Incident review: a primary dies under load

Blameless review of a drill on the lab cluster, not of a production incident. Run on 2026-12-22 10:08:37 UTC on
the live instance. Every number comes from the saved run, [`data/failover-run.json`](data/failover-run.json).

## Summary

One of three primaries was killed and was replaced after 3624 ms. With default client settings, 2336
lookups failed, the last one 5985 ms after the kill. 231 of 1314 writes that Redis had acknowledged did not
survive. Nothing was operated on by hand.

## Conditions

Redis 7.4.6, 3 primaries and 3 replicas on one host, `cluster-node-timeout` 2000 ms, no persistence,
`cluster-require-full-coverage no`. 1200 lookups a second, open loop. A separate writer sent about 1000 numbered
writes a second to the victim shard. The replication link was broken 250 ms before the kill to stand in for a
network fault between zones; in an earlier run where the replica could reconnect before the kill, none were lost.

## Timeline, relative to the kill

| Time | Event |
|---|---|
| -0.26 s | break the replication link of primary 7002 for 250 ms (stands in for a network fault between zones) |
| +0.00 s | SIGKILL primary 7002 |
| +2.61 s | node 7001 suspects it (PFAIL) after 2618 ms |
| +2.64 s | the majority agrees it has failed (FAIL) after 2650 ms |
| +3.62 s | replica 7005 is elected primary after 3624 ms |
| +9.66 s | 2336 caller errors; 1314 acknowledged writes, 231 of them gone |
| +9.66 s | restart node 7002; it rejoins as a replica and copies the data |
| +9.66 s | restart node 7002 |

## Impact

- Callers: 2336 errors. The errors went on for 2361 ms after the cluster already had a new primary.
- Data: 231 acknowledged writes lost.
- Other shards: unaffected.

## Why

- **Detection took 2618 ms.** A node is suspected only after `cluster-node-timeout`, then needs a majority of primaries to agree.
- **Election took until 3624 ms.** The replica waits 500 ms plus a random delay before asking for votes.
- **Errors outlasted the election.** The default client had not learned the new slot map. This part is ours to tune.
- **Writes were lost** because replication is asynchronous: the primary answered before its replica had the write
  ([Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)).

## The same failure with changes

| round | PFAIL | FAIL | new primary | caller errors | last error at | errors went on after election | p99 ms after | worst ms | steady after | writes acknowledged | of them lost | not confirmed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A  primary dies, default client | 2618 ms | 2650 ms | 3624 ms | 2336 | 5985 ms | 2361 ms | 118.1 | 136.1 | 6000 ms | 1314 | 231 | n/a |
| B  primary dies, tuned client, WAIT 1 | 2345 ms | 2440 ms | 3154 ms | 0 | none | none | 544.8 | 607.3 | 3600 ms | 1119 | 0 | 3 |
| C  planned failover, default client | n/a | n/a | 48 ms | 0 | none | none | 25.2 | 32.0 | 0 ms | 1107 | 0 | n/a |

Round B used tighter timeouts, a 250 ms budget, a slot map refresh every 500 ms, a fallback to the store of
record, and `WAIT 1`. Round C was a planned `CLUSTER FAILOVER`.

| write | p50 ms | p99 ms |
|---|---|---|
| SET | 0.176 | 0.357 |
| SET then WAIT 1 | 0.456 | 0.736 |

`WAIT` cost here is on one host. Across zones it adds the network round trip.

## What varies between runs

Over five runs of round A that night: election 2.8 to 4.3 s, caller errors 2336 to 3221, lost writes 192 to 235.
Those runs shared key names, so a later run could hide a loss, and did not check that the primary was
answering before the kill. With both fixed, ten valid kills gave 3.2 to 4.7 s and 227 to 235 lost writes without `WAIT`.
In round B the tuned client's errors ran from 0 to 540, because the fallback store runs at its limit during the
outage. The planned failover took 19 to 57 ms with no errors. No write confirmed by `WAIT` was lost.

## Actions

| Action | Kind |
|---|---|
| Set client timeouts, a request budget and a topology refresh; test them with a failover before the peak | prevent |
| Give the store fallback a concurrency limit, so a shard outage cannot queue requests for a second | mitigate |
| Use `WAIT` for writes that must not be lost, and treat a short answer as a failure | prevent |
| Run `test-failover` on the real service each quarter and record the same columns | detect |
| Plan maintenance as a planned failover | prevent |

`WAIT` narrows the loss window. It does not make Redis strongly consistent.
