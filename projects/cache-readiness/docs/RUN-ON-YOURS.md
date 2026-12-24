# Run it on your own cluster

cachecheck only reads. There are two ways to use it: let it connect, or give it files.

## The ACL user

```
ACL SETUSER cachecheck on >'choose-a-password' %R~* resetchannels -@all +ping +hello +info +cluster|info +cluster|shards +cluster|slots +slowlog|get +scan +type +ttl +memory|usage +readonly
```

No write command, no `CONFIG`, `KEYS` or `MONITOR`, and no `@read` category, so it cannot read a value with `GET`.
`%R~*` lets `TYPE`, `TTL` and `MEMORY USAGE` look at any key, read only. On ElastiCache use the same access
string on an RBAC user ([AWS](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Clusters.RBAC.html)). The
Terraform module in [`infra/terraform`](../infra/terraform) creates one; a test runs the collector with
exactly the module's access string.

## Commands issued

| Command | Where | How often |
|---|---|---|
| `PING`, `CLUSTER INFO`, `CLUSTER SHARDS` | the node you name | once (`CLUSTER SLOTS` only if `SHARDS` fails) |
| `INFO server clients memory stats replication cpu keyspace` | every node | twice, 2 s apart |
| `READONLY`, `SCAN` | one replica per shard | the whole keyspace in pages of 1000, 2 ms apart |
| `TTL`, `TYPE`, `MEMORY USAGE` | one replica per shard | every n-th key, at most 3000 per shard |
| `SLOWLOG GET 128` | every node | once |

The walk is the whole keyspace on purpose. In cluster mode Redis 7.4 `SCAN` goes slot by slot, so stopping
after the first few thousand keys samples only the low slots. The walk stops after 2000 pages (about two
million keys a shard) and the report then says that only the lower slots were seen.

`--scan-primary` samples on primaries, `--sample -1` turns sampling off (SK2 then reads "not checked"),
`--scan-pause` slows the walk.

## Load it adds, measured

Measured on 2026-12-22 on the lab cluster (Redis 7.4.6, 40,000 to 60,000 keys a shard, all on one 28 core host):

- One review: 25,900 to 26,600 commands, 2.5 s of wall time (2 s of it is waiting between the two `INFO` samples).
- Command time on a sampled replica (integration test run): 14 to 19 ms in total. On a primary: under 1 ms.
- Service p99 under load (1200 lookups a second), three pairs of 20 s windows: 23.4 to 24.1 ms without a review,
  23.7 to 24.1 ms with reviews back to back. No difference seen. The load generator sent in 5 ms steps then; it now uses 1 ms, so today's figures are a little lower.
- One test run with Go's race detector on, on a busy host, showed 102 ms with reviews and 25 ms without. There the
  tool, the service and the load generator share one slowed process, so measure on your own system.

These are small-cluster figures. `MEMORY USAGE` on large collections costs more, and `SCAN` grows with the
keyspace. Try `--sample -1` first, or run against a replica you can spare.

## Connect

```
export CACHE_PASSWORD=...
cachecheck collect --addr clustercfg.example.cache.amazonaws.com:6379 \
  --user cachecheck --password-env CACHE_PASSWORD --tls -o snap.json
cachecheck review --snapshot snap.json --plan plan.json \
  --metrics http://prometheus:9090 --peak 2 --format md
```

`review` exits 0 with no failing check, 1 with one or more, 2 if it could not run.

The snapshot holds counts, sizes, node addresses, the slow log's command names and durations, and the ten
largest keys per shard with digits masked. Hash tags are kept as they are, because they are what you act on. If
your tags contain customer identifiers, treat the file accordingly. `--keep-key-names` keeps full names.

## No connection at all

```
terraform show -json tfplan > plan.json
cachecheck review --plan plan.json --metrics metrics.csv --peak 2
```

`metrics.csv` has the header `timestamp,node,metric,value`, RFC 3339 times, and the CloudWatch metric names
`EngineCPUUtilization`, `CPUUtilization`, `DatabaseMemoryUsagePercentage`, `FreeableMemory`, `SwapUsage`,
`Evictions`, `CurrConnections`, `ReplicationLag`. In `aws cloudwatch get-metric-data`, set each query's
`Label` to `"<node> <MetricName>"` and convert:

```
jq -r '"timestamp,node,metric,value",
  (.MetricDataResults[] | (.Label|split(" ")) as $l | range(.Timestamps|length) as $i
   | [.Timestamps[$i], $l[0], $l[1], .Values[$i]] | @csv)' data.json > metrics.csv
```

With files only, most cluster checks read "not checked". That is not a pass.

## Your own limits

Limits marked "ours" can be changed: `--thresholds limits.json`, for example
`{"memory_warn_ratio": 0.7, "skew_fail": 2.5}`. The defaults are in
[`internal/checks/checks.go`](../internal/checks/checks.go).

## As a service

`cachecheck serve --addr ... --interval 60s` reviews on a schedule and serves `/health`, `/metrics`
(`cachecheck_findings{id,verdict}`) and the latest report. Kubernetes manifests are in [`infra/k8s`](../infra/k8s).

## Not supported

ElastiCache Serverless, Memcached, AWS API calls, any write. Valkey is not claimed: on Valkey 8.1 every integration test passes except the scale-in proof.
