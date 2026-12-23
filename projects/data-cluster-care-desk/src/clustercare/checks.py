"""Health rules per data store. Each finding carries the change that fixes it, so a plan can be rehearsed."""

from dataclasses import dataclass, field

# Elasticsearch disk watermarks (low 85, high 90, flood 95 percent) are the product defaults; the rest are team rules.
DISK_WARN, DISK_HIGH, DISK_FLOOD = 85, 90, 95
SHARDS_PER_GB_HEAP = 25
MAX_HEAP_GB = 31
SNAPSHOT_MAX_AGE_H = 26


@dataclass
class Step:
    title: str
    precheck: str
    change: str
    verify: str
    rollback: str
    tasks: list = field(default_factory=list)
    by_hand: bool = False


@dataclass
class Finding:
    id: str
    severity: str
    title: str
    evidence: str
    risk: str
    step: Step
    fix: dict
    order: int = 50


def pct(part, whole):
    return 100.0 * part / whole if whole else 0.0


def shell(name, cmd, **extra):
    return {"name": name, "ansible.builtin.command": cmd, **extra}


def es_call(name, method, path, body=None, **extra):
    args = {"url": "{{ es_url }}" + path, "method": method, "return_content": True}
    if body is not None:
        args |= {"body_format": "json", "body": body}
    return {"name": name, "ansible.builtin.uri": args, **extra}


def elasticsearch(r):
    out = []
    disk = pct(r.disk_used_gb, r.disk_total_gb)
    if disk >= DISK_WARN:
        sev = "critical" if disk >= DISK_HIGH else "warning"
        add = r.disk_total_gb * 0.5
        out.append(Finding(
            "es-disk", sev, "Data disks are past the watermark",
            f"{disk:.0f}% used ({r.disk_used_gb:.0f} of {r.disk_total_gb:.0f} GB). "
            f"Elasticsearch defaults: {DISK_WARN}% low, {DISK_HIGH}% high, {DISK_FLOOD}% flood stage.",
            f"Replicas stop allocating at the low watermark; at {DISK_FLOOD}% indices become read-only.",
            Step("Grow the data disks", "Cluster settings show no allocation filter left over from older work.",
                 f"Grow data disk by {add:.0f} GB (Terraform volume size), one node at a time.",
                 "_cat/allocation shows every node below 85%.",
                 "Volumes cannot shrink; no data is moved or removed, so the larger disk stays.",
                 [es_call("Show disk use per node", "GET", "/_cat/allocation?format=json")], by_hand=True),
            {"disk_total_gb": r.disk_total_gb + add}, order=20))
    if r.indices_without_ilm:
        out.append(Finding(
            "es-ilm", "warning", "Indices have no lifecycle policy",
            f"{r.indices_without_ilm} indices are never rolled over or deleted.",
            "Disk grows until someone deletes by hand.",
            Step("Attach a lifecycle (ILM) policy", "Retention period agreed with the client in writing.",
                 "Create the policy (roll over at 50 GB per primary shard or 7 days, delete after 30 days) "
                 "and set it on the index template.",
                 "_ilm/explain shows each index managed with no error.",
                 "Remove index.lifecycle.name from the template and indices.",
                 [es_call("Create lifecycle policy", "PUT", "/_ilm/policy/app-logs", {"policy": {"phases": {
                     "hot": {"actions": {"rollover": {"max_primary_shard_size": "50gb", "max_age": "7d"}}},
                     "delete": {"min_age": "30d", "actions": {"delete": {}}}}}})], by_hand=True),
            {"indices_without_ilm": 0, "daily_growth_gb": round(r.daily_growth_gb * 0.35, 1)}, order=40))
    per_gb = r.shards / (r.data_nodes * r.heap_gb_per_node)
    if per_gb > SHARDS_PER_GB_HEAP:
        target = int(SHARDS_PER_GB_HEAP * r.data_nodes * r.heap_gb_per_node * 0.8)
        out.append(Finding(
            "es-shards", "warning", "Too many shards for the heap",
            f"{r.shards} shards on {r.data_nodes} data nodes with {r.heap_gb_per_node:g} GB heap: "
            f"{per_gb:.0f} per GB (team limit {SHARDS_PER_GB_HEAP}).",
            "Long garbage collection pauses and slow cluster state updates.",
            Step("Shrink the shard count", "A snapshot from the last 24 hours exists.",
                 f"Lower primaries in the index template, shrink or reindex old indices to about {target} shards.",
                 "_cluster/health shows green and active_shards near the target.",
                 "Restore the affected indices from the snapshot taken before the change.",
                 [es_call("Count shards", "GET", "/_cluster/health")], by_hand=True),
            {"shards": target}, order=50))
    if r.unassigned_shards:
        sev = "critical" if r.status == "red" else "warning"
        out.append(Finding(
            "es-unassigned", sev, f"Cluster is {r.status}: shards are not allocated",
            f"{r.unassigned_shards} unassigned shards.",
            "A second node failure can lose data or take indices offline.",
            Step("Allocate the missing shards", "_cluster/allocation/explain read and its reason addressed (disk first).",
                 "Retry failed allocations.", "_cluster/health returns green.",
                 "Nothing to undo: a retry only asks the cluster to try again.",
                 [es_call("Explain the first unassigned shard", "GET", "/_cluster/allocation/explain"),
                  es_call("Retry failed allocations", "POST", "/_cluster/reroute?retry_failed=true"),
                  es_call("Wait for green", "GET", "/_cluster/health?wait_for_status=green&timeout=60s")]),
            {"unassigned_shards": 0, "status": "green"}, order=30))
    if r.snapshot_age_hours > SNAPSHOT_MAX_AGE_H:
        out.append(Finding(
            "es-snapshot", "critical", "No recent snapshot",
            f"Last successful snapshot was {r.snapshot_age_hours:.0f} hours ago (limit {SNAPSHOT_MAX_AGE_H}).",
            "Data written since then cannot be restored.",
            Step("Take a snapshot before anything else", "The snapshot repository verifies.",
                 "Take a snapshot now and schedule one nightly (SLM).",
                 "Snapshot state is SUCCESS; restore one small index to a test name.",
                 "Delete the new SLM policy.",
                 [es_call("Verify repository", "POST", "/_snapshot/backups/_verify"),
                  es_call("Snapshot now", "PUT", "/_snapshot/backups/pre-change-{{ change_id }}?wait_for_completion=true"),
                  es_call("Schedule nightly snapshots", "PUT", "/_slm/policy/nightly", {
                      "schedule": "0 30 1 * * ?", "name": "<nightly-{now/d}>", "repository": "backups",
                      "retention": {"expire_after": "30d", "min_count": 7}})]),
            {"snapshot_age_hours": 0}, order=10))
    if r.heap_gb_per_node > MAX_HEAP_GB or r.heap_gb_per_node > r.ram_gb_per_node / 2:
        target = min(MAX_HEAP_GB, r.ram_gb_per_node / 2)
        out.append(Finding(
            "es-heap", "warning", "Heap is set too high",
            f"{r.heap_gb_per_node:g} GB heap on {r.ram_gb_per_node:g} GB nodes.",
            "Less file system cache, and above about 31 GB Java loses compressed pointers.",
            Step("Lower the heap", "Cluster is green.", f"Set heap to {target:g} GB with a rolling restart.",
                 "Each node rejoins and the cluster returns to green before the next.",
                 "Put the old jvm.options file back and restart that node.", []),
            {"heap_gb_per_node": target}, order=60))
    return out


def redis(r):
    out = []
    used = pct(r.used_memory_gb, r.maxmemory_gb) if r.maxmemory_gb else 0.0
    cli = "redis-cli -h {{ redis_host }}"
    if not r.maxmemory_gb:
        limit = round(r.node_memory_gb * 0.7, 1)
        out.append(Finding(
            "redis-nolimit", "critical", "No memory limit is set",
            f"maxmemory is 0 on a {r.node_memory_gb:g} GB node.",
            "Redis grows until the operating system kills it.",
            Step("Set maxmemory", "Current used_memory is below the new limit.", f"Set maxmemory to {limit:g} GB.",
                 "CONFIG GET maxmemory shows the new value.", "CONFIG SET maxmemory 0.",
                 [shell("Set maxmemory", f"{cli} CONFIG SET maxmemory {int(limit * 1024)}mb")]),
            {"maxmemory_gb": limit}, order=20))
    elif used >= 85:
        limit = round(r.maxmemory_gb * 1.5, 1)
        out.append(Finding(
            "redis-memory", "critical" if used >= 92 else "warning", "Memory is close to the limit",
            f"used_memory {r.used_memory_gb:g} GB of maxmemory {r.maxmemory_gb:g} GB ({used:.0f}%).",
            "Writes are refused or keys are evicted, depending on the eviction policy.",
            Step("Raise maxmemory on a larger node", "Replica is in sync (master_link_status up).",
                 f"Resize replica, fail over, resize the old primary, then set maxmemory to {limit:g} GB.",
                 "used_memory below 70% of maxmemory.", "Fail back to the original node size.",
                 [shell("Set maxmemory", f"{cli} CONFIG SET maxmemory {int(limit * 1024)}mb"),
                  shell("Persist the setting", f"{cli} CONFIG REWRITE")], by_hand=True),
            {"maxmemory_gb": limit, "node_memory_gb": max(r.node_memory_gb, round(limit / 0.7, 1))}, order=15))
    wanted = "allkeys-lru" if r.role == "cache" else "noeviction"
    lossy = r.role == "store" and r.maxmemory_policy != "noeviction"
    refusing = r.role == "cache" and r.maxmemory_policy == "noeviction"
    if lossy or refusing:
        out.append(Finding(
            "redis-policy", "critical" if lossy else "warning", "Eviction policy does not match how the data is used",
            f"maxmemory-policy is {r.maxmemory_policy} on a Redis used as a {r.role}.",
            "Records that exist nowhere else are silently evicted." if lossy
            else "A full cache returns errors on writes instead of dropping old entries.",
            Step("Change the eviction policy", "Client confirms whether these keys can be rebuilt.",
                 f"Set maxmemory-policy to {wanted} and write it to redis.conf.",
                 "CONFIG GET maxmemory-policy; evicted_keys behaves as expected.",
                 f"CONFIG SET maxmemory-policy {r.maxmemory_policy}.",
                 [shell("Set eviction policy", f"{cli} CONFIG SET maxmemory-policy {wanted}"),
                  shell("Persist the setting", f"{cli} CONFIG REWRITE")]),
            {"maxmemory_policy": wanted, **({"evicted_keys_per_min": 0} if lossy else {})}, order=20))
    ratio = pct(r.keyspace_hits, r.keyspace_hits + r.keyspace_misses)
    if r.role == "cache" and ratio < 90:
        out.append(Finding(
            "redis-hits", "warning", "Cache hit ratio is low",
            f"{ratio:.0f}% of lookups hit (keyspace_hits / (hits + misses)).",
            "Misses fall through to the database behind the cache.",
            Step("Find what is missing", "None: read only.",
                 "Sample keys and TTLs with the application team; fix short TTLs or missing warm-up.",
                 "Hit ratio above 90% over one day.", "Nothing changes on the server.",
                 [shell("Read stats", f"{cli} INFO stats", changed_when=False)], by_hand=True),
            {}, order=80))
    if r.role == "store" and not r.aof_enabled:
        out.append(Finding(
            "redis-aof", "critical", "Writes are not persisted between snapshots",
            f"appendonly no; last RDB save {r.rdb_last_save_age_min} minutes ago.",
            f"A crash now loses up to {r.rdb_last_save_age_min} minutes of data.",
            Step("Turn on the append only file", "Free disk at least twice used_memory.",
                 "appendonly yes, appendfsync everysec, saved to redis.conf.",
                 "INFO persistence shows aof_enabled:1 and aof_last_write_status:ok.", "CONFIG SET appendonly no.",
                 [shell("Enable AOF", f"{cli} CONFIG SET appendonly yes"),
                  shell("Persist the setting", f"{cli} CONFIG REWRITE")]),
            {"aof_enabled": True, "rdb_last_save_age_min": 0}, order=10))
    if r.connected_replicas < 1 or r.sentinels < 3:
        out.append(Finding(
            "redis-ha", "critical" if r.connected_replicas < 1 else "warning", "Failover will not work as expected",
            f"{r.connected_replicas} replicas connected, {r.sentinels} Sentinels (need 1 and 3).",
            "Losing the primary means a manual recovery.",
            Step("Restore redundancy and drill it", "Replica disk and memory match the primary.",
                 "Add the replica and Sentinels, then run a planned failover in the change window.",
                 "SENTINEL ckquorum passes; the application reconnects after the drill.",
                 "Fail back to the original primary.",
                 [shell("Check quorum", "redis-cli -h {{ sentinel_host }} -p 26379 SENTINEL ckquorum mymaster",
                        changed_when=False)], by_hand=True),
            {"connected_replicas": max(1, r.connected_replicas), "sentinels": max(3, r.sentinels)}, order=40))
    return out


def kafka(r):
    out = []
    bs = "--bootstrap-server {{ bootstrap }}"
    if r.under_replicated_partitions:
        out.append(Finding(
            "kafka-urp", "critical", "Partitions are under-replicated",
            f"{r.under_replicated_partitions} partitions have fewer in-sync replicas than configured.",
            "Another broker failure can stop writes or lose data.",
            Step("Bring replicas back in sync", "Broker logs name the cause (disk, network, long GC).",
                 "Repair and restart the lagging broker, one at a time.",
                 "kafka-topics --under-replicated-partitions returns nothing.",
                 "Stop the broker again; leaders stay on healthy brokers.",
                 [shell("List under-replicated partitions",
                        f"kafka-topics.sh {bs} --describe --under-replicated-partitions", changed_when=False)],
                 by_hand=True),
            {"under_replicated_partitions": 0}, order=10))
    if r.replication_factor >= 3 and r.min_insync_replicas < 2:
        out.append(Finding(
            "kafka-minisr", "warning", "A write can be acknowledged by one broker only",
            f"replication.factor {r.replication_factor}, min.insync.replicas {r.min_insync_replicas}.",
            "With acks=all, losing that broker loses acknowledged messages.",
            Step("Require two in-sync replicas", "No under-replicated partitions, producers use acks=all.",
                 f"Set min.insync.replicas=2 on {r.topic}.", "kafka-configs --describe shows the value.",
                 f"Set min.insync.replicas back to {r.min_insync_replicas}.",
                 [shell("Set min.insync.replicas",
                        f"kafka-configs.sh {bs} --alter --entity-type topics --entity-name {r.topic} "
                        "--add-config min.insync.replicas=2")]),
            {"min_insync_replicas": 2}, order=30))
    if r.unclean_leader_election:
        out.append(Finding(
            "kafka-unclean", "warning", "Out-of-date replicas may become leader",
            "unclean.leader.election.enable is true.", "A failover can silently drop messages.",
            Step("Disable unclean leader election", "Client accepts a partition staying offline over losing data.",
                 "Set unclean.leader.election.enable=false on the topic.", "kafka-configs --describe shows false.",
                 "Set it back to true.",
                 [shell("Disable unclean election",
                        f"kafka-configs.sh {bs} --alter --entity-type topics --entity-name {r.topic} "
                        "--add-config unclean.leader.election.enable=false")]),
            {"unclean_leader_election": False}, order=40))
    growing = r.consume_rate_per_s < r.produce_rate_per_s
    lag_hours = r.consumer_lag / r.produce_rate_per_s / 3600 if r.produce_rate_per_s else 0.0
    if r.consumer_lag and (growing or lag_hours > r.retention_hours * 0.25):
        if growing:
            left = max(r.retention_hours - lag_hours, 0) / (1 - r.consume_rate_per_s / r.produce_rate_per_s)
            risk = f"Unread messages start to be deleted in about {left:.0f} hours if nothing changes."
        else:
            risk = "The backlog is a large share of the retention window."
        more = min(r.partitions, max(r.consumers + 1, int(r.consumers * r.produce_rate_per_s * 1.3
                                                          / max(r.consume_rate_per_s, 1)) + 1))
        rate = int(r.consume_rate_per_s * more / r.consumers)
        out.append(Finding(
            "kafka-lag", "critical" if growing else "warning", "Consumers are falling behind",
            f"Group {r.consumer_group}: {r.consumer_lag:,} messages behind, about {lag_hours:.1f} h old; "
            f"producing {r.produce_rate_per_s:,}/s, consuming {r.consume_rate_per_s:,}/s. "
            f"Retention is {r.retention_hours} h.",
            risk,
            Step("Scale the consumer group",
                 f"Partitions ({r.partitions}) allow more consumers; consumer handler is safe to run in parallel.",
                 f"Raise consumers from {r.consumers} to {more}.",
                 "Lag falls on every partition for 15 minutes.", f"Scale back to {r.consumers} consumers.",
                 [shell("Scale consumers", f"kubectl -n {{{{ kube_namespace }}}} scale deploy/{r.consumer_group} "
                                           f"--replicas={more}"),
                  shell("Show lag", f"kafka-consumer-groups.sh {bs} --describe --group {r.consumer_group}",
                        changed_when=False)]),
            {"consumers": more, "consume_rate_per_s": rate,
             "consumer_lag": 0 if rate > r.produce_rate_per_s else r.consumer_lag}, order=20))
    disk = pct(r.disk_used_gb, r.disk_total_gb)
    if disk >= 80:
        out.append(Finding(
            "kafka-disk", "warning", "Broker disks are filling",
            f"{disk:.0f}% used.", "A full disk takes the broker offline.",
            Step("Grow disks", "No consumer needs a replay that the change would block.",
                 "Add broker volume capacity with Terraform, one broker at a time.",
                 "Disk use below 70% on every broker.", "Volumes cannot shrink; no data is removed."),
            {"disk_total_gb": round(r.disk_total_gb * 1.5)},
            order=50))
    return out


ENGINES = {"elasticsearch": elasticsearch, "redis": redis, "kafka": kafka}


def run(engine, readings):
    return sorted(ENGINES[engine](readings), key=lambda f: (f.order, f.id))
