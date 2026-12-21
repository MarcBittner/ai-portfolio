from __future__ import annotations

import math
import random

NEARFULL = 0.85
REPLICAS = 3
OSD_WATCH_COMMIT_MS = 15.0
OSD_SLOW_COMMIT_MS = 25.0
CPU_OVERCOMMIT_WATCH = 4.0

CLUSTERS = {
    "rbx-prod": {"site": "OVH bare metal", "nodes": 9, "osds_per_node": 10, "osd_tb": 3.84, "used_raw_tb": 232.0, "growth_tb_day": 0.9, "ceph": "18.2", "pve": "8.2"},
    "fsn-prod": {"site": "Hetzner dedicated", "nodes": 6, "osds_per_node": 8, "osd_tb": 3.84, "used_raw_tb": 138.0, "growth_tb_day": 0.5, "ceph": "17.2", "pve": "8.1"},
    "colo-dev": {
        "site": "Own bare metal (colo)",
        "nodes": 4,
        "osds_per_node": 6,
        "osd_tb": 1.92,
        "used_raw_tb": 17.0,
        "growth_tb_day": 0.2,
        "ceph": "18.2",
        "pve": "8.2",
    },
}

NODE_SIZE = {"vcpu": 64, "mem_gb": 512}

RATES = {
    "proxmox-ovh": {"vcpu": 6.5, "gb": 1.1, "billing": "flat", "invoice": "OVH dedicated servers"},
    "proxmox-hetzner": {"vcpu": 5.8, "gb": 0.95, "billing": "flat", "invoice": "Hetzner dedicated servers"},
    "proxmox-colo": {"vcpu": 5.2, "gb": 0.9, "billing": "flat", "invoice": "Colo power and cross-connects"},
    "aws": {"vcpu": 20.0, "gb": 3.75, "billing": "usage", "invoice": "AWS EC2 and EBS usage"},
    "gcp": {"vcpu": 19.5, "gb": 3.9, "billing": "usage", "invoice": "GCP Compute Engine usage"},
}

# id, platform, role, vcpu, mem_gb, cpu_p95, mem_p95, is_db
W = [
    ("ovh-clickhouse-1", "proxmox-ovh", "ClickHouse shard", 32, 256, 0.71, 0.82, True),
    ("ovh-clickhouse-2", "proxmox-ovh", "ClickHouse shard", 32, 256, 0.66, 0.79, True),
    ("ovh-pg-primary", "proxmox-ovh", "PostgreSQL primary", 16, 128, 0.48, 0.74, True),
    ("ovh-pg-replica-a", "proxmox-ovh", "PostgreSQL replica", 16, 128, 0.14, 0.31, True),
    ("ovh-pg-replica-b", "proxmox-ovh", "PostgreSQL replica", 16, 128, 0.12, 0.29, True),
    ("ovh-aerospike-1", "proxmox-ovh", "Aerospike node", 24, 192, 0.52, 0.88, True),
    ("ovh-api-1", "proxmox-ovh", "API worker", 16, 64, 0.58, 0.61, False),
    ("ovh-api-2", "proxmox-ovh", "API worker", 16, 64, 0.55, 0.57, False),
    ("ovh-etl-batch", "proxmox-ovh", "ETL batch", 24, 96, 0.09, 0.22, False),
    ("ovh-gitlab-runner-1", "proxmox-ovh", "GitLab CI runner", 16, 32, 0.21, 0.34, False),
    ("fsn-pg-analytics", "proxmox-hetzner", "PostgreSQL analytics", 16, 128, 0.18, 0.37, True),
    ("fsn-aerospike-1", "proxmox-hetzner", "Aerospike node", 24, 192, 0.49, 0.84, True),
    ("fsn-kafka-1", "proxmox-hetzner", "Kafka broker", 12, 48, 0.37, 0.52, False),
    ("fsn-kafka-2", "proxmox-hetzner", "Kafka broker", 12, 48, 0.35, 0.50, False),
    ("fsn-ingest-1", "proxmox-hetzner", "Ingest worker", 16, 48, 0.62, 0.55, False),
    ("fsn-dev-replica-1", "proxmox-hetzner", "Dev data replica", 16, 96, 0.07, 0.19, False),
    ("fsn-dev-replica-2", "proxmox-hetzner", "Dev data replica", 16, 96, 0.06, 0.17, False),
    ("colo-dev-k8s-1", "proxmox-colo", "Dev Kubernetes worker", 16, 64, 0.16, 0.28, False),
    ("colo-dev-k8s-2", "proxmox-colo", "Dev Kubernetes worker", 16, 64, 0.13, 0.25, False),
    ("colo-dev-pg", "proxmox-colo", "Dev PostgreSQL", 8, 64, 0.11, 0.18, True),
    ("aws-edge-api-1", "aws", "Edge API (m6i.4xlarge)", 16, 64, 0.41, 0.46, False),
    ("aws-edge-api-2", "aws", "Edge API (m6i.4xlarge)", 16, 64, 0.39, 0.44, False),
    ("aws-ci-runners", "aws", "CI runner pool (c6i.8xlarge)", 32, 64, 0.18, 0.33, False),
    ("aws-analytics-ec2", "aws", "Analytics (r6i.4xlarge)", 16, 128, 0.27, 0.41, False),
    ("aws-bastion", "aws", "Bastion (m6i.xlarge)", 4, 16, 0.03, 0.12, False),
    ("gcp-staging-pool-a", "gcp", "Staging GKE nodes (n2-standard-16)", 16, 64, 0.22, 0.38, False),
    ("gcp-staging-pool-b", "gcp", "Staging GKE nodes (n2-standard-16)", 16, 64, 0.19, 0.35, False),
    ("gcp-bigquery-etl", "gcp", "ETL workers (n2-highmem-8)", 8, 64, 0.64, 0.71, False),
    ("gcp-ml-batch", "gcp", "ML batch (n2-standard-32)", 32, 128, 0.88, 0.62, False),
]

BILLS = {
    "AWS EC2 and EBS usage": [18420, 18710, 18690, 18940, 18330, 17980],
    "GCP Compute Engine usage": [9210, 9340, 9280, 9410, 8900, 8760],
    "OVH dedicated servers": [7800, 7800, 7800, 7800, 7800, 7150],
    "Hetzner dedicated servers": [3240, 3240, 3240, 3240, 3240, 3240],
    "Colo power and cross-connects": [1640, 1655, 1640, 1650, 1648, 1652],
}
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]

# line, change, expected monthly saving, invoice before, invoice after, why it did or did not reach the bill
PAST = [
    ("AWS EC2 and EBS usage", "CI runner pool c6i.8xlarge to c6i.4xlarge", 280, 18940, 18664, ""),
    ("GCP Compute Engine usage", "Staging node pool 12 to 8 nodes", 610, 9410, 8822, ""),
    (
        "AWS EC2 and EBS usage",
        "Analytics r6i.4xlarge to r6i.2xlarge",
        420,
        18940,
        18940,
        "Covered by a Compute Savings Plan commit: the commit is billed either way. Lower the commitment at the 2027-03 renewal.",
    ),
    (
        "Hetzner dedicated servers",
        "Dev data replicas cut from 16 to 8 vCPU",
        190,
        3240,
        3240,
        "Dedicated servers bill flat. The saving is 16 vCPU freed, not money, until a node can be cancelled.",
    ),
    ("OVH dedicated servers", "Cancelled idle dedicated server after draining it", 650, 7800, 7150, ""),
]

# Where the estate runs: provider, kind, site, cluster (None for cloud), platform key, invoice line, what it runs.
ESTATE = [
    {
        "provider": "OVH",
        "kind": "Bare metal",
        "site": "Roubaix rbx-prod",
        "cluster": "rbx-prod",
        "platform": "proxmox-ovh",
        "invoice": "OVH dedicated servers",
        "runs": "Proxmox VE 8.2 and Ceph 18.2",
    },
    {
        "provider": "Hetzner",
        "kind": "Dedicated servers",
        "site": "Falkenstein fsn-prod",
        "cluster": "fsn-prod",
        "platform": "proxmox-hetzner",
        "invoice": "Hetzner dedicated servers",
        "runs": "Proxmox VE 8.1 and Ceph 17.2",
    },
    {
        "provider": "Own bare metal (colo)",
        "kind": "Colo rack",
        "site": "own rack colo-dev",
        "cluster": "colo-dev",
        "platform": "proxmox-colo",
        "invoice": "Colo power and cross-connects",
        "runs": "Proxmox VE 8.2 and Ceph 18.2",
    },
    {
        "provider": "AWS",
        "kind": "EC2 and EBS",
        "site": "us-west-2, eu-central-1",
        "cluster": None,
        "platform": "aws",
        "invoice": "AWS EC2 and EBS usage",
        "runs": "Edge API, CI runners, analytics, bastion",
    },
    {
        "provider": "GCP",
        "kind": "Compute Engine and GKE",
        "site": "us-central1, europe-west1",
        "cluster": None,
        "platform": "gcp",
        "invoice": "GCP Compute Engine usage",
        "runs": "Staging GKE pools, BigQuery ETL, ML batch",
    },
]

# 30-day peak sample metrics per cluster.
PERF = {
    "rbx-prod": {
        "commit_p95_ms": 12.5,
        "commit_p99_ms": 19.0,
        "slow_ops": 0,
        "read_mbs": 940,
        "write_mbs": 610,
        "backfill_mbs": 0,
        "scrub": "deep-scrub 4/90 OSDs",
        "cpu_overcommit": 4.6,
        "hot_osd": "osd.41 on rbx-05",
        "hot_osd_ms": 18.0,
    },
    "fsn-prod": {
        "commit_p95_ms": 31.0,
        "commit_p99_ms": 58.0,
        "slow_ops": 14,
        "read_mbs": 420,
        "write_mbs": 260,
        "backfill_mbs": 18,
        "scrub": "deep-scrub paused",
        "cpu_overcommit": 3.1,
        "hot_osd": "osd.19 on fsn-04",
        "hot_osd_ms": 74.0,
    },
    "colo-dev": {
        "commit_p95_ms": 8.0,
        "commit_p99_ms": 12.5,
        "slow_ops": 0,
        "read_mbs": 150,
        "write_mbs": 90,
        "backfill_mbs": 0,
        "scrub": "deep-scrub 24/24 done",
        "cpu_overcommit": 2.1,
        "hot_osd": "osd.7 on colo-03",
        "hot_osd_ms": 11.0,
    },
}

INCIDENTS = [
    {
        "id": "INC-2317",
        "title": "fsn-prod OSDs slow during a deep scrub; writes queue behind one failing disk",
        "cluster": "fsn-prod",
        "severity": "sev-2",
        "status": "open",
        "opened": "2026-12-20 09:42",
        "resolved": None,
        "impact": "Analytics ingestion p95 write latency up 3.4x; no data loss.",
        "timeline": [
            ("09:42", "Alert: ceph_prod_osd_commit_latency p95 above 25 ms on fsn-prod"),
            ("09:44", "On-call confirms 14 slow ops and a hot OSD on fsn-04"),
            ("09:51", "Deep-scrub runs paused to stop competing I/O"),
            ("09:58", "smartctl shows reallocated sectors on the osd.19 data disk"),
            ("10:05", "osd.19 marked down and out; backfill at 18 MB/s"),
            ("10:20", "Write p95 back down to 14 ms; replacement disk being installed"),
        ],
        "root_cause": "A failing disk on fsn-04 (osd.19) stalled commits; a scheduled deep scrub at peak made it visible.",
        "runbook": [
            "Confirm with ceph health detail and ceph osd perf which OSD is slow.",
            "Pause scrubs during business hours: ceph osd set noscrub and ceph osd set nodeep-scrub.",
            "Check SMART on the slow OSD's disk before touching the OSD.",
            "Mark the failing OSD out (ceph osd out osd.19); let backfill finish before replacing the disk.",
            "Replace the disk, let Ceph reweight it in, then clear noscrub and nodeep-scrub.",
        ],
        "follow_up": "Schedule deep scrubs in a low-traffic window; add SMART alerts before the OSD fails.",
    },
    {
        "id": "INC-2298",
        "title": "rbx-prod node reboot while a second node was draining: headroom gate held",
        "cluster": "rbx-prod",
        "severity": "sev-3",
        "status": "resolved",
        "opened": "2026-12-09 02:10",
        "resolved": "2026-12-09 02:48",
        "impact": "No production impact; backfill 1.4 TB finished in 38 min.",
        "timeline": [
            ("02:10", "rbx-07 rebooted by a scheduled kernel update; OSDs 61-70 went down"),
            ("02:12", "Ceph reported degraded PGs; no nearfull threshold crossed"),
            ("02:19", "Backfill started toward the remaining eight nodes"),
            ("02:48", "All PGs active+clean; node-loss gate predicted the headroom"),
        ],
        "root_cause": "A kernel update rebooted one node while rbx-06 was already draining; the upgrade gate had reserved headroom for one node.",
        "runbook": [
            "Check ceph -s for degraded PGs and nearfull flags.",
            "Verify no second node is draining before rebooting another.",
            "Watch backfill with ceph -w until PGs are active+clean.",
            "Resume upgrades only after the cluster reports no misplaced or degraded objects.",
        ],
        "follow_up": "Add a maintenance lock so node reboots cannot overlap with a drain.",
    },
    {
        "id": "INC-2241",
        "title": "OVH PostgreSQL replica stalled after a live VM migration",
        "cluster": "rbx-prod",
        "severity": "sev-2",
        "status": "resolved",
        "opened": "2026-11-22 14:05",
        "resolved": "2026-11-22 14:37",
        "impact": "Replica lag 11 min on one analytics replica; primary unaffected.",
        "timeline": [
            ("14:05", "Alert: replica lag above 5 min after a Proxmox live migration"),
            ("14:09", "iostat on the host shows high fsync latency on the new node"),
            ("14:16", "Found a writeback cache setting on the migrated RBD disk"),
            ("14:24", "Disk cache switched to none; migration kept, replica restarted"),
            ("14:37", "Lag back under 30 s; replica active+clean"),
        ],
        "root_cause": "The migrated VM inherited a writeback RBD cache setting; fsync latency on the target node stalled WAL replay.",
        "runbook": [
            "Check replica lag and pg_stat_wal_receiver on the replica.",
            "Compare qm config <vmid> disk cache settings between source and target node.",
            "Set cache to none on database disks and restart the replica.",
            "Watch replay until lag is under 30 s before closing the incident.",
        ],
        "follow_up": "Encode the cache setting in the VM template so a migration cannot change it.",
    },
]


def ceph_cluster(cid: str) -> dict:
    c = CLUSTERS[cid]
    osds = c["nodes"] * c["osds_per_node"]
    raw = round(osds * c["osd_tb"], 1)
    used = c["used_raw_tb"]
    node_raw = c["osds_per_node"] * c["osd_tb"]
    raw_after = raw - node_raw
    limit_now = NEARFULL * raw
    limit_n1 = NEARFULL * raw_after
    g = c["growth_tb_day"]
    r = random.Random(sum(map(ord, cid)))
    mean = used / raw
    spread = 0.04 + 0.015 * (cid == "fsn-prod")
    util = sorted(min(0.97, max(0.05, r.gauss(mean, spread))) for _ in range(osds))
    survives = used <= limit_n1
    return {
        "id": cid,
        "site": c["site"],
        "nodes": c["nodes"],
        "osds": osds,
        "versions": f"Ceph {c['ceph']} / Proxmox VE {c['pve']}",
        "raw_tb": raw,
        "used_raw_tb": used,
        "usable_tb": round(raw / REPLICAS, 1),
        "used_pct": round(100 * used / raw, 1),
        "growth_tb_day": g,
        "days_to_nearfull": math.floor((limit_now - used) / g),
        "after_node_loss_pct": round(100 * used / raw_after, 1),
        "survives_node_loss": survives,
        "days_to_nearfull_after_loss": math.floor((limit_n1 - used) / g) if survives else 0,
        "tb_short_after_loss": 0.0 if survives else round(used - limit_n1, 1),
        "osd_min_pct": round(100 * util[0], 1),
        "osd_max_pct": round(100 * util[-1], 1),
        "osds_over_80": sum(1 for u in util if u >= 0.80),
        "upgrade": upgrade_verdict(cid, survives, round(used - limit_n1, 1), c["osd_tb"]),
    }


def upgrade_verdict(cid: str, survives: bool, short_tb: float, osd_tb: float) -> dict:
    if survives:
        return {"ok": True, "text": "Rolling upgrade is safe: one node out at a time keeps every OSD below nearfull."}
    disks = math.ceil(short_tb / (NEARFULL * osd_tb))
    return {
        "ok": False,
        "text": (
            f"Blocked: with one node out the cluster passes nearfull ({int(NEARFULL * 100)}%) and Ceph stops rebalancing. "
            f"Add about {disks} OSDs of {osd_tb} TB first, then upgrade."
        ),
    }


def clusters() -> list[dict]:
    return [ceph_cluster(c) for c in CLUSTERS]


def estate() -> dict:
    rows = []
    for e in ESTATE:
        plat = e["platform"]
        if e["cluster"]:
            c = CLUSTERS[e["cluster"]]
            nodes = c["nodes"]
            vcpu = nodes * NODE_SIZE["vcpu"]
            mem = nodes * NODE_SIZE["mem_gb"]
            size = f"{nodes} nodes"
        else:
            ws = [w for w in W if w[1] == plat]
            nodes = len(ws)
            vcpu = sum(w[3] for w in ws)
            mem = sum(w[4] for w in ws)
            size = f"{nodes} instances"
        rows.append(
            {
                "provider": e["provider"],
                "kind": e["kind"],
                "site": e["site"],
                "cluster": e["cluster"],
                "platform": plat,
                "runs": e["runs"],
                "nodes": nodes,
                "size": size,
                "vcpu": vcpu,
                "mem_gb": mem,
                "workloads": sum(1 for w in W if w[1] == plat),
                "monthly": BILLS[e["invoice"]][-1],
            }
        )
    owned = sum(r["monthly"] for r in rows if r["platform"].startswith("proxmox"))
    cloud = sum(r["monthly"] for r in rows if r["platform"] in ("aws", "gcp"))
    return {"rows": rows, "owned_monthly": owned, "cloud_monthly": cloud, "total_monthly": owned + cloud}


def perf_verdict(p: dict) -> dict:
    if p["slow_ops"] > 0:
        return {"state": "investigate", "text": f"{p['slow_ops']} slow ops: find the slow OSD before the next scrub."}
    if p["commit_p95_ms"] > OSD_SLOW_COMMIT_MS:
        return {"state": "degraded", "text": f"p95 commit latency {p['commit_p95_ms']} ms is above {OSD_SLOW_COMMIT_MS} ms with no slow ops yet."}
    if p["commit_p95_ms"] > OSD_WATCH_COMMIT_MS:
        return {"state": "watch", "text": f"p95 commit latency {p['commit_p95_ms']} ms is above the {OSD_WATCH_COMMIT_MS} ms watch line."}
    if p["cpu_overcommit"] > CPU_OVERCOMMIT_WATCH:
        return {"state": "watch", "text": f"CPU overcommit {p['cpu_overcommit']}x is above {CPU_OVERCOMMIT_WATCH}x on the Proxmox nodes."}
    return {"state": "healthy", "text": "OSD latency, slow ops and CPU overcommit are inside target."}


def performance() -> list[dict]:
    out = []
    for cid, p in PERF.items():
        c = ceph_cluster(cid)
        open_inc = next((i["id"] for i in INCIDENTS if i["cluster"] == cid and i["status"] == "open"), None)
        out.append(
            {
                "id": cid,
                "site": c["site"],
                "osds": c["osds"],
                "commit_p95_ms": p["commit_p95_ms"],
                "commit_p99_ms": p["commit_p99_ms"],
                "slow_ops": p["slow_ops"],
                "read_mbs": p["read_mbs"],
                "write_mbs": p["write_mbs"],
                "backfill_mbs": p["backfill_mbs"],
                "scrub": p["scrub"],
                "cpu_overcommit": p["cpu_overcommit"],
                "hot_osd": p["hot_osd"],
                "hot_osd_ms": p["hot_osd_ms"],
                "verdict": perf_verdict(p),
                "open_incident": open_inc,
            }
        )
    return out


def incidents() -> list[dict]:
    out = []
    for inc in INCIDENTS:
        out.append({k: inc[k] for k in ("id", "title", "cluster", "severity", "status", "opened", "resolved", "impact")} | {"steps": len(inc["runbook"])})
    return out


def incident(iid: str) -> dict:
    for inc in INCIDENTS:
        if inc["id"] == iid:
            return dict(inc)
    raise KeyError(iid)


def workloads() -> list[dict]:
    out = []
    for wid, plat, role, vcpu, mem, cpu, mp, db in W:
        rate = RATES[plat]
        cost = vcpu * rate["vcpu"] + mem * rate["gb"]
        t_cpu, t_mem = 0.60, (0.60 if db else 0.75)
        nv = max(2, 2 * math.ceil(vcpu * cpu / t_cpu / 2))
        nm = max(4, 4 * math.ceil(mem * mp / t_mem / 4))
        nv, nm = min(nv, vcpu), min(nm, mem)
        new_cost = nv * rate["vcpu"] + nm * rate["gb"]
        hot = cpu > 0.80 or mp > 0.85
        out.append(
            {
                "id": wid,
                "platform": plat,
                "role": role,
                "vcpu": vcpu,
                "mem_gb": mem,
                "cpu_p95_pct": round(100 * cpu),
                "mem_p95_pct": round(100 * mp),
                "target_vcpu": nv,
                "target_mem_gb": nm,
                "monthly": round(cost),
                "saving": 0 if hot else round(cost - new_cost),
                "action": "keep (running hot)" if hot else ("resize" if (nv, nm) != (vcpu, mem) else "keep"),
                "billing": rate["billing"],
                "invoice": rate["invoice"],
            }
        )
    return out


def plan(ids: list[str]) -> dict:
    by = {w["id"]: w for w in workloads()}
    unknown = [i for i in ids if i not in by]
    if unknown:
        raise KeyError(unknown[0])
    chosen = [by[i] for i in dict.fromkeys(ids) if by[i]["saving"] > 0]
    lines = []
    for inv in BILLS:
        mine = [w for w in chosen if w["invoice"] == inv]
        latest = BILLS[inv][-1]
        usage = bool(mine) and mine[0]["billing"] == "usage"
        on_bill = sum(w["saving"] for w in mine) if usage else 0
        freed_v = sum(w["vcpu"] - w["target_vcpu"] for w in mine)
        freed_m = sum(w["mem_gb"] - w["target_mem_gb"] for w in mine)
        lines.append(
            {
                "invoice": inv,
                "latest": latest,
                "projected": latest - on_bill,
                "on_next_invoice": on_bill,
                "paper_saving": sum(w["saving"] for w in mine),
                "freed_vcpu": freed_v,
                "freed_mem_gb": freed_m,
                "note": ""
                if usage or not mine
                else (
                    "Flat bill: nothing changes until freed capacity lets a "
                    f"{NODE_SIZE['vcpu']} vCPU / {NODE_SIZE['mem_gb']} GB node be cancelled "
                    f"({round(100 * min(freed_v / NODE_SIZE['vcpu'], freed_m / NODE_SIZE['mem_gb']))}% of one node so far)."
                ),
            }
        )
    return {
        "selected": [w["id"] for w in chosen],
        "paper_saving": sum(w["saving"] for w in chosen),
        "on_next_invoice": sum(x["on_next_invoice"] for x in lines),
        "lines": lines,
    }


def verdict(expected: float, observed: float) -> str:
    if expected <= 0:
        return "n/a"
    r = observed / expected
    return "verified on the bill" if r >= 0.9 else ("partly on the bill" if r > 0 else "not on the bill")


def past_changes() -> list[dict]:
    out = []
    for inv, change, exp, before, after, why in PAST:
        obs = before - after
        out.append(
            {
                "invoice": inv,
                "change": change,
                "expected": exp,
                "invoice_before": before,
                "invoice_after": after,
                "observed": obs,
                "verdict": verdict(exp, obs),
                "why": why,
            }
        )
    return out


def bills() -> dict:
    return {"months": MONTHS, "lines": [{"invoice": k, "amounts": v, "latest": v[-1]} for k, v in BILLS.items()], "total_latest": sum(v[-1] for v in BILLS.values())}
