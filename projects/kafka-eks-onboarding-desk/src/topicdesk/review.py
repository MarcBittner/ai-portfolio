"""Rules, broker and node capacity, monthly cost and SLO numbers for one topic-and-namespace request."""
import math
import re

from .platform import CLUSTER, NODES, PRICES

NAME = re.compile(r"[a-z][a-z0-9-]{1,30}")
TOPIC = re.compile(r"[a-z][a-z0-9-]{0,30}\.[a-z][a-z0-9-]{0,30}\.[a-z][a-z0-9-]{0,30}\.v[1-9]")
HEADROOM = 1.25
MONTH_S = 30 * 24 * 3600


def partitions_needed(q):
    return math.ceil(q["peak_mb_s"] * HEADROOM / q["consumer_mb_s_per_partition"])


def capacity(q):
    """Per broker, after this topic is added. With a zone lost, the brokers left carry all the traffic."""
    c = CLUSTER
    left = c["brokers"] - c["brokers"] // c["zones"]
    disk = q["avg_mb_s"] * 3600 * q["retention_hours"] * q["replication_factor"] / 1024 / c["brokers"]
    net_in = c["net_in_mb_s"] + q["peak_mb_s"] * q["replication_factor"] / c["brokers"]
    out_copies = q["consumer_groups"] + q["replication_factor"] - 1
    net_out = c["net_out_mb_s"] + q["peak_mb_s"] * out_copies / c["brokers"]
    nodes_left = NODES["count"] - NODES["count"] // NODES["zones"]

    def pct(value, full):
        return round(100 * value / full)

    return {
        "disk_before_pct": pct(c["disk_used_gb"], c["disk_gb"]),
        "disk_after_pct": pct(c["disk_used_gb"] + disk, c["disk_gb"]),
        "disk_added_gb": round(disk),
        "net_in_pct": pct(net_in, c["net_mb_s"]),
        "net_out_pct": pct(net_out, c["net_mb_s"]),
        "net_in_zone_lost_pct": pct(net_in * c["brokers"] / left, c["net_mb_s"]),
        "net_out_zone_lost_pct": pct(net_out * c["brokers"] / left, c["net_mb_s"]),
        "cpu_free_zone_lost": round(nodes_left * NODES["vcpu"] - NODES["requested_vcpu"], 1),
        "mem_free_zone_lost": round(nodes_left * NODES["mem_gib"] - NODES["requested_mem_gib"], 1),
        "cpu_at_max": round(q["max_pods"] * q["cpu_per_pod"], 1),
        "mem_at_max": round(q["max_pods"] * q["mem_gib_per_pod"], 1),
    }


def checks(q, cap):
    rf, isr, need = q["replication_factor"], q["min_insync_replicas"], partitions_needed(q)
    out = []

    def rule(rid, title, ok, found, fix):
        out.append({"id": rid, "title": title, "ok": bool(ok), "found": found, "fix": "" if ok else fix})

    rule("names", "Topic and team names", NAME.fullmatch(q["team"]) and TOPIC.fullmatch(q["topic"]),
         f"team {q['team']!r}, topic {q['topic']!r}",
         "Use team.domain.event.v1 in lower case, for example checkout.orders.placed.v1.")
    rule("replicas", "Copies of each partition", rf >= 3, f"replication factor {rf}", "Use 3, one in each zone.")
    rule("isr", "Writes survive a broker restart without losing data", 2 <= isr < rf,
         f"min.insync.replicas {isr} with replication factor {rf}",
         "Set it one below the replication factor, and at least 2.")
    rule("acks", "Producer waits for the copies", q["acks"] == "all", f"acks={q['acks']}",
         "Use acks=all, or one broker failure can lose acknowledged messages.")
    rule("partitions", "Consumers can keep up at peak", q["partitions"] >= need,
         f"{q['partitions']} partitions, {need} needed for {q['peak_mb_s']:g} MB/s with 25% headroom",
         f"Raise to {need}. Adding them later moves keys between partitions.")
    rule("schema", "Old consumers can read new messages", q["schema_check"] != "none",
         f"schema check: {q['schema_check']}", "Require backward compatibility in the schema registry.")
    rule("iam", "Access is limited to this topic", q["iam"] == "this-topic",
         "all Kafka actions on every topic" if q["iam"] != "this-topic" else "read and write on this topic only",
         "Grant read and write on this topic and its consumer group only.")
    rule("disk", "Broker disks stay under the limit", cap["disk_after_pct"] <= CLUSTER["disk_limit_pct"],
         f"disks go from {cap['disk_before_pct']}% to {cap['disk_after_pct']}% (limit {CLUSTER['disk_limit_pct']}%)",
         "Keep messages for fewer hours, or add brokers first.")
    worst = max(cap["net_in_zone_lost_pct"], cap["net_out_zone_lost_pct"])
    rule("network", "Brokers cope with a zone lost at peak", worst <= CLUSTER["net_limit_pct"],
         f"busiest direction {worst}% of broker network with one zone lost (limit {CLUSTER['net_limit_pct']}%)",
         "Add brokers, or compress on the producer, before this topic goes live.")
    rule("nodes", "Pods fit on the nodes with a zone lost",
         cap["cpu_at_max"] <= cap["cpu_free_zone_lost"] and cap["mem_at_max"] <= cap["mem_free_zone_lost"],
         f"{cap['cpu_at_max']:g} vCPU and {cap['mem_at_max']:g} GiB at {q['max_pods']} pods; free "
         f"{cap['cpu_free_zone_lost']:g} vCPU and {cap['mem_free_zone_lost']:g} GiB",
         "Lower the most pods or their requests, or add a node group.")
    rule("scaling", "Pod range makes sense", q["pods"] <= q["max_pods"] <= q["partitions"],
         f"{q['pods']} pods, at most {q['max_pods']}, {q['partitions']} partitions",
         "Keep usual pods at or below the most pods, and the most at or below the partition count: "
         "extra consumers in a group sit idle.")
    return out


def fixed(q):
    """The same request with every fix that a form field can carry. Capacity shortfalls of the cluster stay."""
    f = dict(q)
    if not NAME.fullmatch(f["team"]):
        f["team"] = "my-team"
    if not TOPIC.fullmatch(f["topic"]):
        stem = re.sub(r"[^a-z0-9-]", "", f["topic"].lower()).lstrip("-0123456789")[:30] or "events"
        f["topic"] = f"{f['team']}.{stem}.changed.v1"
    f["replication_factor"] = max(3, f["replication_factor"])
    f["min_insync_replicas"] = f["replication_factor"] - 1
    f.update(acks="all", iam="this-topic")
    if f["schema_check"] == "none":
        f["schema_check"] = "backward"
    f["partitions"] = min(1000, max(f["partitions"], partitions_needed(f)))
    free = capacity(f)
    fit = min(free["cpu_free_zone_lost"] / f["cpu_per_pod"], free["mem_free_zone_lost"] / f["mem_gib_per_pod"])
    f["max_pods"] = max(1, min(f["max_pods"], f["partitions"], int(fit)))
    f["pods"] = min(f["pods"], f["max_pods"])
    while f["retention_hours"] > 1 and capacity(f)["disk_after_pct"] > CLUSTER["disk_limit_pct"]:
        f["retention_hours"] -= 1
    return f


def cost(q):
    gb_month = q["avg_mb_s"] * MONTH_S / 1024
    stored = q["avg_mb_s"] * 3600 * q["retention_hours"] * q["replication_factor"] / 1024
    rows = [
        ("Broker storage", stored * PRICES["storage_gb_month"], f"{stored:,.0f} GB kept, all copies"),
        ("Copying between zones", gb_month * (q["replication_factor"] - 1) * PRICES["cross_zone_gb"],
         f"{gb_month:,.0f} GB a month written, other copies: {q['replication_factor'] - 1}"),
        ("Pod CPU", q["pods"] * q["cpu_per_pod"] * PRICES["vcpu_month"], f"{q['pods'] * q['cpu_per_pod']:g} vCPU"),
        ("Pod memory", q["pods"] * q["mem_gib_per_pod"] * PRICES["mem_gib_month"],
         f"{q['pods'] * q['mem_gib_per_pod']:g} GiB"),
    ]
    lines = [{"name": name, "usd": round(usd, 2), "basis": basis} for name, usd, basis in rows]
    total = round(sum(line["usd"] for line in lines), 2)
    messages = q["avg_mb_s"] * 1024 / q["message_kb"] * MONTH_S
    return {"lines": lines, "total": total, "per_million_messages": round(total / (messages / 1e6), 3)}


def slo(q):
    budget = 1 - q["availability_slo"] / 100
    return {
        "budget_minutes": round(30 * 24 * 60 * budget, 1),
        "fast_burn_error_pct": round(100 * 14.4 * budget, 3),
        "slow_burn_error_pct": round(100 * 6 * budget, 3),
        "lag_alert_messages": round(q["avg_mb_s"] * 1024 / q["message_kb"] * 300),
    }
