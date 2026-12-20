from __future__ import annotations

import math
import random

NEARFULL = 0.85
REPLICAS = 3

CLUSTERS = {
    "rbx-prod": {"site": "OVH bare metal", "nodes": 9, "osds_per_node": 10, "osd_tb": 3.84, "used_raw_tb": 232.0, "growth_tb_day": 0.9, "ceph": "18.2", "pve": "8.2"},
    "fsn-prod": {"site": "Hetzner dedicated", "nodes": 6, "osds_per_node": 8, "osd_tb": 3.84, "used_raw_tb": 138.0, "growth_tb_day": 0.5, "ceph": "17.2", "pve": "8.1"},
    "colo-dev": {"site": "Own bare metal (colo)", "nodes": 4, "osds_per_node": 6, "osd_tb": 1.92, "used_raw_tb": 17.0, "growth_tb_day": 0.2, "ceph": "18.2", "pve": "8.2"},
}

NODE_BILL = {"OVH bare metal": 650.0, "Hetzner dedicated": 540.0, "Own bare metal (colo)": 410.0}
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
    ("AWS EC2 and EBS usage", "Analytics r6i.4xlarge to r6i.2xlarge", 420, 18940, 18940, "Covered by a Compute Savings Plan commit: the commit is billed either way. Lower the commitment at the 2027-03 renewal."),
    ("Hetzner dedicated servers", "Dev data replicas cut from 16 to 8 vCPU", 190, 3240, 3240, "Dedicated servers bill flat. The saving is 16 vCPU freed, not money, until a node can be cancelled."),
    ("OVH dedicated servers", "Cancelled idle dedicated server after draining it", 650, 7800, 7150, ""),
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
        "text": f"Blocked: with one node out the cluster passes nearfull ({int(NEARFULL * 100)}%) and Ceph stops rebalancing. Add about {disks} OSDs of {osd_tb} TB first, then upgrade.",
    }


def clusters() -> list[dict]:
    return [ceph_cluster(c) for c in CLUSTERS]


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
                "note": "" if usage or not mine else f"Flat bill: nothing changes until freed capacity lets a {NODE_SIZE['vcpu']} vCPU / {NODE_SIZE['mem_gb']} GB node be cancelled ({round(100 * min(freed_v / NODE_SIZE['vcpu'], freed_m / NODE_SIZE['mem_gb']))}% of one node so far).",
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
        out.append({"invoice": inv, "change": change, "expected": exp, "invoice_before": before, "invoice_after": after, "observed": obs, "verdict": verdict(exp, obs), "why": why})
    return out


def bills() -> dict:
    return {"months": MONTHS, "lines": [{"invoice": k, "amounts": v, "latest": v[-1]} for k, v in BILLS.items()], "total_latest": sum(v[-1] for v in BILLS.values())}
